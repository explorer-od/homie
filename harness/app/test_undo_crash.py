"""Undo after a write is cut half way: the last saved change is still taken back (REC-3)."""

import json
from pathlib import Path

import pytest

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_request_1 import Request
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageFullError
from harness.ports.storage import AppendRequest, FakeStore, UndoOutcome, UndoRequest, WriteOutcome
from harness.runner.runner import receipt_for

KEY = "secret-key-for-tests"
PARTS = ("mic", "speaker", "screen")
LISTS_MANIFEST = Path(__file__).resolve().parents[2] / "items" / "skills" / "lists" / "item.json"
LISTS = Item.model_validate(json.loads(LISTS_MANIFEST.read_text(encoding="utf-8")))


class _PowerCut(BaseException):
    """The process stops here: nothing after this point runs."""


def _runtime(settings: Settings, store: FakeStore | SqlCipherStore, home: str) -> HomieRuntime:
    runtime = HomieRuntime(settings, store=store, clock=FakeClock(100.0))
    item = LISTS
    if runtime.registry.find(home, item.id) is None:
        runtime.registry.install(home, item)
        runtime.registry.switch_on(home, item.id)
    return runtime


def _say(runtime: HomieRuntime, home: str, request_id: str, text: str) -> Answer:
    caller = VerifiedCaller(home, "patch-a", "Bath", PARTS)
    request = Request(format="homie.request/1", request_id=request_id, text=text, held=True)
    return runtime.handle_request(caller, request)


def _entries(runtime: HomieRuntime, home: str) -> list[str]:
    return [entry.value for entry in runtime.records.read(home, LISTS.collections[0])]


class _BreaksOnSoap(FakeStore):
    """Breaks once, after the undo note is written but before the Soap entry is saved."""

    def __init__(self) -> None:
        super().__init__()
        self.armed = True

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        if request.value == "Soap" and self.armed:
            self.armed = False
            raise RuntimeError("broke before the entry was saved")
        return super().append_entry(home_id, request, deadline_s=deadline_s)


def test_rec3_undo_after_a_break_between_the_note_and_the_add(tmp_path: Path) -> None:
    settings = Settings("127.0.0.1", 8080, tmp_path, KEY)
    runtime = _runtime(settings, _BreaksOnSoap(), "home-a")
    assert _say(runtime, "home-a", "r1", "Milk is over").status == "done"
    assert _say(runtime, "home-a", "r2", "Soap is over").status == "failed"
    assert _entries(runtime, "home-a") == ["Milk"]

    assert _say(runtime, "home-a", "r3", "undo").status == "done"
    assert _entries(runtime, "home-a") == []
    # Repeats after the undo bring nothing back and move undo nowhere.
    assert _say(runtime, "home-a", "r1", "Milk is over").status == "done"
    assert _say(runtime, "home-a", "r3", "undo").status == "failed"
    assert _entries(runtime, "home-a") == []
    # The retried Soap is saved now, and is the next thing undone; then nothing is left.
    assert _say(runtime, "home-a", "r2", "Soap is over").status == "done"
    assert _say(runtime, "home-a", "r4", "undo").status == "done"
    assert _say(runtime, "home-a", "r2", "Soap is over").status == "done"
    assert _say(runtime, "home-a", "r5", "undo").status == "failed"
    assert _entries(runtime, "home-a") == []


class _CutsPower(SqlCipherStore):
    """A real store whose process stops once at the named write."""

    def __init__(self, data_dir: Path, master_key: str) -> None:
        super().__init__(data_dir, master_key)
        self.cut_at = ""

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        if self.cut_at == "add":
            raise _PowerCut
        return super().append_entry(home_id, request, deadline_s=deadline_s)

    def undo_request(self, home_id: str, request: UndoRequest, *, deadline_s: float) -> UndoOutcome:
        if self.cut_at == "undo":
            raise _PowerCut
        return super().undo_request(home_id, request, deadline_s=deadline_s)


def test_rec3_power_cut_during_an_add_or_an_undo_then_restart(tmp_path: Path) -> None:
    settings = Settings("127.0.0.1", 8080, tmp_path, KEY)
    home = "home-a"
    first = _runtime(settings, _CutsPower(tmp_path, KEY), home)
    # Data from the previous version: Milk saved, and its receipt as the single undo pointer.
    milk = receipt_for(home, "patch-a", "r1")
    first.records.add(home, LISTS.collections[0], "Milk", dedupe=True, receipt_id=milk)
    first.records.put_kv(home, "undo_target", json.dumps(["patch-a", LISTS.id]), milk)
    other = _runtime(settings, SqlCipherStore(tmp_path, KEY), "home-b")
    assert _say(other, "home-b", "r1", "Rice is over").status == "done"

    cutting = _CutsPower(tmp_path, KEY)
    cutting.cut_at = "add"
    with pytest.raises(_PowerCut):
        _say(_runtime(settings, cutting, home), home, "r2", "Soap is over")
    cutting.cut_at = "undo"
    with pytest.raises(_PowerCut):
        _say(_runtime(settings, cutting, home), home, "r3", "undo")

    again = HomieRuntime(settings, clock=FakeClock(130.0))
    assert _entries(again, home) == ["Milk"]
    assert _say(again, home, "r3", "undo").status == "done"
    assert _entries(again, home) == []
    assert _say(again, home, "r3", "undo").status == "failed"
    assert _say(again, "home-b", "r2", "undo").status == "done"
    assert _entries(again, "home-b") == []


class _LosesUndoMark(FakeStore):
    """Refuses every undo note written while an undo is being made."""

    def __init__(self) -> None:
        super().__init__()
        self.full = False

    def put_kv(
        self, home_id: str, namespace: str, key: str, value: str, *, deadline_s: float
    ) -> None:
        if namespace == "undo_target" and self.full:
            raise StorageFullError("full")
        super().put_kv(home_id, namespace, key, value, deadline_s=deadline_s)


def test_rec3_undo_whose_note_cannot_be_written_takes_nothing(tmp_path: Path) -> None:
    store = _LosesUndoMark()
    runtime = _runtime(Settings("127.0.0.1", 8080, tmp_path, KEY), store, "home-a")
    assert _say(runtime, "home-a", "r1", "Milk is over").status == "done"
    store.full = True
    assert _say(runtime, "home-a", "r2", "undo").status == "failed"
    assert _entries(runtime, "home-a") == ["Milk"]
    store.full = False
    assert _say(runtime, "home-a", "r3", "undo").status == "done"
    assert _entries(runtime, "home-a") == []

"""Undo through the runtime: scoped to the patch and item, durable, ten minutes (REC-3)."""

import json
from pathlib import Path

import pytest

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem, ItemAbilitiesItemPhrasesItem
from contracts.generated.homie_request_1 import Request
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.errors import PortTimeoutError, StorageFullError
from harness.ports.storage import AppendRequest, FakeStore, WriteOutcome

UNDO_WINDOW_S = 600.0
LISTS_MANIFEST = Path(__file__).resolve().parents[2] / "items" / "skills" / "lists" / "item.json"
ALL_PARTS = ("mic", "speaker", "screen", "light")


def _notes_item() -> Item:
    def phrase(pattern: str, done: str) -> ItemAbilitiesItemPhrasesItem:
        return ItemAbilitiesItemPhrasesItem(
            language="en",
            pattern=pattern,
            reply_done=done,
            reply_exists="{entry} already saved.",
            reply_failed="No.",
        )

    return Item(
        format="homie.item/1",
        id="demo.notes",
        kind="skill",
        version="1.0.0",
        title="Demo Notes",
        needs_parts=["mic"],
        collections=["notes"],
        abilities=[
            ItemAbilitiesItem(
                id="demo.notes.add",
                action="collection.add",
                collection="notes",
                dedupe=True,
                phrases=[phrase(r"^save (?P<entry>.+)$", "Saved {entry}.")],
            ),
            ItemAbilitiesItem(
                id="demo.notes.undo",
                action="collection.undo",
                collection="notes",
                phrases=[phrase(r"^undo$", "Undone.")],
            ),
            ItemAbilitiesItem(
                id="demo.notes.list",
                action="collection.list",
                collection="notes",
                phrases=[phrase(r"^show$", "Here.")],
            ),
        ],
    )


def _notes_runtime(tmp_path: Path, store: FakeStore, clock: FakeClock) -> HomieRuntime:
    settings = Settings("127.0.0.1", 8080, tmp_path, "secret-key-for-tests")
    runtime = HomieRuntime(settings, store=store, clock=clock)
    item = _notes_item()
    if runtime.registry.find("home-a", item.id) is None:
        runtime.registry.install("home-a", item)
        runtime.registry.switch_on("home-a", item.id)
    return runtime


def _say(runtime: HomieRuntime, patch_id: str, request_id: str, text: str) -> Answer:
    caller = VerifiedCaller("home-a", patch_id, patch_id, ALL_PARTS)
    request = Request(format="homie.request/1", request_id=request_id, text=text, held=True)
    return runtime.handle_request(caller, request)


def _notes(runtime: HomieRuntime) -> list[str]:
    return [entry.value for entry in runtime.records.read("home-a", "notes")]


def test_rec3_undo_from_one_patch_leaves_another_patchs_add(tmp_path: Path) -> None:
    runtime = _notes_runtime(tmp_path, FakeStore(), FakeClock(100.0))
    assert _say(runtime, "patch-a", "r1", "save milk").status == "done"
    assert _say(runtime, "patch-b", "r2", "save soap").status == "done"

    undo_a = _say(runtime, "patch-a", "r3", "undo")
    assert undo_a.status == "done"
    assert _notes(runtime) == ["soap"]

    undo_b = _say(runtime, "patch-b", "r4", "undo")
    assert undo_b.status == "done"
    assert _notes(runtime) == []


def test_rec3_duplicate_add_does_not_change_the_undo_target(tmp_path: Path) -> None:
    runtime = _notes_runtime(tmp_path, FakeStore(), FakeClock(100.0))
    assert _say(runtime, "patch-a", "r1", "save soap").status == "done"
    assert _say(runtime, "patch-a", "r2", "save milk").status == "done"
    dup_a = _say(runtime, "patch-a", "r3", "save soap")
    assert dup_a.spoken == "soap already saved."
    dup_b = _say(runtime, "patch-b", "r4", "save milk")
    assert dup_b.spoken == "milk already saved."

    undo_b = _say(runtime, "patch-b", "r5", "undo")
    assert undo_b.status == "failed"
    assert _notes(runtime) == ["soap", "milk"]

    undo_a = _say(runtime, "patch-a", "r6", "undo")
    assert undo_a.status == "done"
    assert _notes(runtime) == ["soap"]


def test_rec3_undo_refuses_after_an_edit_and_touches_nothing_else(tmp_path: Path) -> None:
    runtime = _notes_runtime(tmp_path, FakeStore(), FakeClock(100.0))
    assert _say(runtime, "patch-a", "r1", "save milk").status == "done"
    assert _say(runtime, "patch-b", "r2", "save soap").status == "done"
    milk = runtime.records.read("home-a", "notes")[0]
    assert runtime.records.edit("home-a", "notes", milk.entry_id, "oat milk")

    undo_a = _say(runtime, "patch-a", "r3", "undo")
    assert undo_a.status == "failed"
    assert _notes(runtime) == ["oat milk", "soap"]


def test_rec3_undo_window_boundary_is_ten_minutes(tmp_path: Path) -> None:
    inside_clock = FakeClock(100.0)
    inside = _notes_runtime(tmp_path / "inside", FakeStore(), inside_clock)
    assert _say(inside, "patch-a", "r1", "save milk").status == "done"
    inside_clock.advance(5.0)
    assert _say(inside, "patch-b", "r2", "save soap").status == "done"
    inside_clock.advance(UNDO_WINDOW_S - 5.0)
    assert _say(inside, "patch-a", "r3", "undo").status == "done"
    assert _notes(inside) == ["soap"]

    outside_clock = FakeClock(100.0)
    outside = _notes_runtime(tmp_path / "outside", FakeStore(), outside_clock)
    assert _say(outside, "patch-a", "r1", "save milk").status == "done"
    outside_clock.advance(5.0)
    assert _say(outside, "patch-b", "r2", "save soap").status == "done"
    outside_clock.advance(UNDO_WINDOW_S - 5.0 + 0.001)
    assert _say(outside, "patch-a", "r3", "undo").status == "failed"
    assert _notes(outside) == ["milk", "soap"]


def test_rec3_first_run_install_and_enable_then_undo_survives_restart(tmp_path: Path) -> None:
    """A fresh home has no items: the owner installs the lists item, then switches it on."""
    store = FakeStore()
    clock = FakeClock(100.0)
    settings = Settings("127.0.0.1", 8080, tmp_path, "secret-key-for-tests")
    first = HomieRuntime(settings, store=store, clock=clock)
    caller = VerifiedCaller("home-new", "patch-a", "Bath", ("mic", "speaker"))

    def say(runtime: HomieRuntime, request_id: str, text: str) -> Answer:
        request = Request(format="homie.request/1", request_id=request_id, text=text, held=True)
        return runtime.handle_request(caller, request)

    assert say(first, "r1", "Milk is over").status == "unsupported"
    item = Item.model_validate(json.loads(LISTS_MANIFEST.read_text(encoding="utf-8")))
    first.registry.install("home-new", item)
    assert say(first, "r2", "Milk is over").status == "unsupported"
    assert first.registry.switch_on("home-new", item.id)
    assert say(first, "r3", "Milk is over").status == "done"

    clock.advance(30.0)
    restarted = HomieRuntime(settings, store=store, clock=clock)
    assert say(restarted, "r4", "undo").status == "done"
    assert restarted.records.read("home-new", item.collections[0]) == []


class _LosesUndoTargetOnce(FakeStore):
    """Fails once to note the undo target, like a cut power line."""

    def __init__(self) -> None:
        super().__init__()
        self.cut = False

    def put_kv(
        self, home_id: str, namespace: str, key: str, value: str, *, deadline_s: float
    ) -> None:
        if namespace == "undo_target" and self.cut:
            self.cut = False
            raise StorageFullError("cut before the undo target was saved")
        super().put_kv(home_id, namespace, key, value, deadline_s=deadline_s)


def test_rec3_a_retried_request_whose_answer_was_lost_can_be_undone(tmp_path: Path) -> None:
    store = _LosesUndoTargetOnce()
    runtime = _notes_runtime(tmp_path, store, FakeClock(100.0))
    assert _say(runtime, "patch-a", "r1", "save soap").status == "done"
    store.cut = True
    assert _say(runtime, "patch-a", "r2", "save milk").status == "failed"
    assert _notes(runtime) == ["soap"]

    retry = _say(runtime, "patch-a", "r2", "save milk")
    assert retry.status == "done"
    assert _say(runtime, "patch-b", "r3", "save milk").status == "done"
    undo = _say(runtime, "patch-a", "r4", "undo")
    assert undo.status == "done"
    assert _notes(runtime) == ["soap"]


def test_retry_preserves_newer_undo_target(tmp_path: Path) -> None:
    """A late repeat of an older request never moves undo off the newer change (REC-3)."""
    runtime = _notes_runtime(tmp_path, FakeStore(), FakeClock(100.0))
    assert _say(runtime, "patch-a", "r1", "save milk").status == "done"
    assert _say(runtime, "patch-a", "r2", "save soap").status == "done"
    replay = _say(runtime, "patch-a", "r1", "save milk")
    assert replay.spoken == "milk already saved."

    undo = _say(runtime, "patch-a", "r3", "undo")
    assert undo.status == "done"
    assert _notes(runtime) == ["milk"]


def test_undo_after_target_write_failure(tmp_path: Path) -> None:
    """A failed answer means nothing was saved, and undo still takes back the newest change."""
    store = _LosesUndoTargetOnce()
    runtime = _notes_runtime(tmp_path, store, FakeClock(100.0))
    assert _say(runtime, "patch-a", "r1", "save soap").status == "done"
    store.cut = True
    failed = _say(runtime, "patch-a", "r2", "save milk")
    assert failed.status == "failed"
    assert _notes(runtime) == ["soap"]

    assert _say(runtime, "patch-a", "r3", "save milk").status == "done"
    assert _say(runtime, "patch-a", "r4", "undo").status == "done"
    assert _notes(runtime) == ["soap"]


class _TimesOutAfterSaving(FakeStore):
    """Saves the entry, then reports a time-out once, so the caller cannot tell it was saved."""

    def __init__(self) -> None:
        super().__init__()
        self.slow = False

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        outcome = super().append_entry(home_id, request, deadline_s=deadline_s)
        if self.slow:
            self.slow = False
            raise PortTimeoutError("saved, but the answer came too late")
        return outcome


def test_undo_after_an_uncertain_add_takes_back_that_add(tmp_path: Path) -> None:
    store = _TimesOutAfterSaving()
    runtime = _notes_runtime(tmp_path, store, FakeClock(100.0))
    assert _say(runtime, "patch-a", "r1", "save soap").status == "done"
    store.slow = True
    assert _say(runtime, "patch-a", "r2", "save milk").status == "failed"
    assert _notes(runtime) == ["soap", "milk"]

    assert _say(runtime, "patch-a", "r3", "undo").status == "done"
    assert _notes(runtime) == ["soap"]


def test_oversize_entry_before_commit(tmp_path: Path) -> None:
    """An entry too long for a list line is refused unsaved; older long values still show."""
    runtime = _notes_runtime(tmp_path, FakeStore(), FakeClock(100.0))
    longest = "a" * 200
    assert _say(runtime, "patch-a", "r1", f"save {longest}").status == "done"
    too_long = _say(runtime, "patch-a", "r2", "save " + "b" * 201)
    assert too_long.status == "failed"
    assert too_long.spoken == "That is too long to save."
    assert _notes(runtime) == [longest]
    assert _say(runtime, "patch-a", "r3", "undo").status == "done"

    older = "c" * 450
    runtime.records.add("home-a", "notes", older, dedupe=True, receipt_id="rc-older")
    runtime.records.add("home-a", "notes", "soap", dedupe=True, receipt_id="rc-soap")
    shown = _say(runtime, "patch-a", "r4", "show")
    assert shown.status == "done"
    assert shown.lines == ["c" * 199 + "\u2026", "soap"]
    assert _notes(runtime) == [older, "soap"]


@pytest.mark.parametrize(
    ("language", "ending", "reply"),
    [
        ("hi", " ख़त्म हो गया", "यह सहेजने के लिए बहुत लंबा है."),
        ("mr", " संपले", "हे जतन करण्यासाठी खूप लांब आहे."),
    ],
)
def test_oversize_entry_is_refused_in_its_own_language(
    tmp_path: Path, language: str, ending: str, reply: str
) -> None:
    runtime = HomieRuntime(
        Settings("127.0.0.1", 8080, tmp_path, "secret-key-for-tests"),
        store=FakeStore(),
        clock=FakeClock(100.0),
    )
    item = Item.model_validate(json.loads(LISTS_MANIFEST.read_text(encoding="utf-8")))
    runtime.registry.install("home-a", item)
    runtime.registry.switch_on("home-a", item.id)
    caller = VerifiedCaller("home-a", "patch-a", "Bath", ("mic", "speaker"))
    text = "क" * 201 + ending
    request = Request(
        format="homie.request/1", request_id="r1", text=text, held=True, language=language
    )
    answer = runtime.handle_request(caller, request)
    assert (answer.status, answer.spoken) == ("failed", reply)
    assert runtime.records.read("home-a", item.collections[0]) == []


def test_entry_whose_reply_would_not_fit_is_refused_unsaved(tmp_path: Path) -> None:
    runtime = _notes_runtime(tmp_path, FakeStore(), FakeClock(100.0))
    add = _notes_item().abilities[0]
    long_reply = add.phrases[0].model_copy(
        update={"pattern": r"^keep (?P<entry>.+)$", "reply_done": "Kept " + "x" * 150 + " {entry}."}
    )
    keeper = _notes_item().model_copy(
        update={
            "id": "demo.keeper",
            "abilities": [
                add.model_copy(update={"id": "demo.keeper.add", "phrases": [long_reply]})
            ],
        }
    )
    runtime.registry.install("home-a", keeper)
    runtime.registry.switch_on("home-a", keeper.id)
    assert _say(runtime, "patch-a", "r1", "keep " + "d" * 140).status == "done"
    refused = _say(runtime, "patch-a", "r2", "keep " + "e" * 150)
    assert (refused.status, refused.spoken) == ("failed", "That is too long to save.")
    assert _notes(runtime) == ["d" * 140]

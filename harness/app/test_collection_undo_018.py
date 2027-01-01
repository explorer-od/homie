"""Runtime tests for Rule 6 phone approval and undo safety on collection mutations (018 T02)."""

import json
from pathlib import Path

import pytest

from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.engine_settings import EngineSettings
from harness.app.owner import switch_on
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.app.wiring import EngineLinks
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.engine import BurstResult, EnginePort, Goal, Perform
from harness.ports.storage import FakeStore
from harness.runner.job_types import JobConfig


class _StepEngine(EnginePort):
    """Scripted engine that invokes one configured ability per burst."""

    def __init__(self, calls: list[tuple[str, str]]) -> None:
        self._calls = list(calls)

    def burst(
        self, goal: Goal, perform: Perform, *, max_rounds: int, deadline_s: float
    ) -> BurstResult:
        del goal, max_rounds, deadline_s
        if self._calls:
            ability_id, value = self._calls.pop(0)
            perform(ability_id, value)
        return BurstResult("finished", "Done.", rounds=1)


def _runtime(
    tmp_path: Path, *, calls: list[tuple[str, str]] | None = None
) -> tuple[HomieRuntime, FakeStore, VerifiedCaller, VerifiedCaller]:
    store = FakeStore()
    links = EngineLinks(engine=_StepEngine(calls)) if calls is not None else None
    engine_cfg = EngineSettings(kind="fake" if calls is not None else "off", config=JobConfig())
    rt = HomieRuntime(
        Settings(
            host="127.0.0.1",
            port=0,
            data_dir=tmp_path,
            master_key="test-master-secret-undo-018-2",
            bootstrap_home="home-u",
            engine=engine_cfg,
        ),
        store=store,
        clock=FakeClock(2000.0),
        links=links,
    )
    lists_item = Path(__file__).resolve().parents[2] / "items" / "skills" / "lists" / "item.json"
    switch_on(rt.registry, "home-u", (lists_item,))
    p_code = rt.front_door.issue_code("home-u")
    ph_code = rt.front_door.issue_code("home-u", approver=True)
    patch = rt.front_door.verify(
        rt.front_door.pair(
            Pair(format="homie.pair/1", code=p_code, label="Kitchen", parts=["mic", "speaker"])
        ).token
    )
    phone = rt.front_door.verify(
        rt.front_door.pair(
            Pair(format="homie.pair/1", code=ph_code, label="Phone", parts=["screen"])
        ).token
    )
    return rt, store, patch, phone


def _ask(rt: HomieRuntime, patch: VerifiedCaller, req_id: str, text: str) -> tuple[str, str]:
    ans = rt.handle_request(
        patch,
        Request(format="homie.request/1", request_id=req_id, text=text, language="en", held=True),
    )
    return ans.status, ans.spoken


def _approve_waiting(rt: HomieRuntime, phone: VerifiedCaller) -> None:
    waiting = rt.waiting_approvals(phone)
    assert len(waiting) == 1
    assert waiting[0].offers == ["once"]
    approved = waiting[0].model_copy(update={"decision": "yes", "lasts": "once"})
    assert rt.handle_approval(phone, approved).status == "done"


def test_app_018_failed_remove_preserves_prior_undo_target(tmp_path: Path) -> None:
    """018 R2: Removing a nonexistent item fails without phone spam and keeps milk undoable."""
    rt, _store, patch, phone = _runtime(tmp_path)
    assert _ask(rt, patch, "f1", "milk is over")[0] == "done"
    assert _ask(rt, patch, "f2", "remove soap")[0] == "failed"
    assert rt.waiting_approvals(phone) == []
    assert _ask(rt, patch, "f3", "undo")[0] == "done"
    assert rt.records.read("home-u", "shopping") == []
    # Direct prepare() clears notes for non-undoable mutations.
    rt.undo_notes.note("home-u", "k", "rc-1")
    rt.undo_notes.prepare("home-u", "k", "collection.remove", "")
    assert rt.undo_notes.target("home-u", "k", ("rc-1",)) == ""


def test_app_018_live_clear_and_remove_require_once_only_phone_approval(tmp_path: Path) -> None:
    """018 R2 / rule 6: Empty clear says empty; populated clear/remove ask once-only on phone."""
    rt, _store, patch, phone = _runtime(tmp_path)
    empty_status, empty_text = _ask(rt, patch, "c0", "clear the list")
    assert empty_status == "failed"
    assert "already empty" in empty_text.lower()
    assert rt.waiting_approvals(phone) == []

    assert _ask(rt, patch, "c1", "eggs are over")[0] == "done"
    clear_status, clear_text = _ask(rt, patch, "c2", "clear the list")
    assert clear_status == "ask"
    assert "already empty" not in clear_text.lower()
    assert "clear all items in shopping list" in rt.waiting_approvals(phone)[0].title.lower()
    _approve_waiting(rt, phone)
    assert rt.records.read("home-u", "shopping") == []


def test_app_018_undo_never_reaches_past_mixed_phrase_and_model_mutations(tmp_path: Path) -> None:
    """018 R2 / rule 6: All 3 mixed phrase+model undo cases keep unrelated items intact."""
    scenarios: list[tuple[list[tuple[str, str]], list[str], list[str]]] = [
        (
            [("homie.lists.add", "eggs")],
            ["milk is over", "please get eggs", "remove milk", "undo"],
            ["eggs"],
        ),
        (
            [("homie.lists.add", "eggs")],
            ["milk is over", "please get eggs", "update milk => oat milk", "undo"],
            ["oat milk", "eggs"],
        ),
        (
            [("homie.lists.remove", "milk")],
            ["milk is over", "eggs are over", "take milk off", "undo"],
            ["eggs"],
        ),
    ]
    for idx, (calls, utterances, expected) in enumerate(scenarios):
        rt, _store, patch, phone = _runtime(tmp_path / f"case-{idx}", calls=calls)
        for step_no, text in enumerate(utterances):
            status, _ = _ask(rt, patch, f"m-{idx}-{step_no}", text)
            if status == "ask":
                _approve_waiting(rt, phone)
        assert [e.value for e in rt.records.read("home-u", "shopping")] == expected


def test_app_018_remove_and_update_approvals_never_touch_replacement_entry(tmp_path: Path) -> None:
    """018 R2: Approving a card for original milk does not remove or update a replacement milk."""
    for idx, cmd in enumerate(("remove milk", "update milk => oat milk")):
        rt, _store, patch, phone = _runtime(tmp_path / f"rep-{idx}")
        assert _ask(rt, patch, "a1", "milk is over")[0] == "done"
        orig_id = rt.records.read("home-u", "shopping")[0].entry_id
        assert _ask(rt, patch, "a2", cmd)[0] == "ask"
        waiting = rt.waiting_approvals(phone)
        assert len(waiting) == 1

        # Replace original milk with a brand-new entry also named milk before approving.
        assert rt.records.remove("home-u", "shopping", "milk") is True
        rt.records.add("home-u", "shopping", "milk", dedupe=False, receipt_id="rc-replacement")
        new_id = rt.records.read("home-u", "shopping")[0].entry_id
        assert new_id != orig_id

        approved = waiting[0].model_copy(update={"decision": "yes", "lasts": "once"})
        rt.handle_approval(phone, approved)
        after = rt.records.read("home-u", "shopping")
        assert [(e.entry_id, e.value) for e in after] == [(new_id, "milk")]


@pytest.mark.parametrize(
    "command",
    ["remove milk", "update milk => oat milk", "clear the list"],
)
def test_app_018_conflicting_manifest_cannot_mark_irreversible_action_undoable(
    tmp_path: Path, command: str
) -> None:
    """Rules 6 & 7: Manifest undo='yes' never marks remove/update/clear undoable."""
    rt, _store, patch, phone = _runtime(tmp_path)
    lists_path = Path(__file__).resolve().parents[2] / "items" / "skills" / "lists" / "item.json"
    raw = json.loads(lists_path.read_text(encoding="utf-8"))
    for ab in raw["abilities"]:
        if ab["action"] in ("collection.remove", "collection.update", "collection.clear"):
            ab["undo"] = "yes"
    item = Item.model_validate(raw)
    rt.registry.install("home-u", item)
    rt.registry.switch_on("home-u", item.id)

    assert _ask(rt, patch, "c1", "milk is over")[0] == "done"
    assert _ask(rt, patch, "c2", command)[0] == "ask"
    waiting = rt.waiting_approvals(phone)
    assert len(waiting) == 1
    assert waiting[0].undoable is False
    assert waiting[0].offers == ["once"]

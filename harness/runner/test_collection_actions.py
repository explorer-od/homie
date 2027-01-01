"""Tests for generic collection.remove, collection.update, collection.clear (018 T02, R2/R6)."""

import json
import re
from pathlib import Path

import pytest

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.gate import ApprovalGrant, Gate, GateRequest, compute_payload_digest
from harness.gate.wider import PatchOwners
from harness.ports import storage as storage_mod
from harness.ports.clock import FakeClock
from harness.ports.engine import BurstResult, EnginePort, Goal, Perform
from harness.ports.errors import StorageFullError
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.job_types import JobConfig, JobParts, JobRequest, ReplyOptions
from harness.runner.jobs import Jobs
from harness.runner.runner import RunInput, Runner, RunResult

ROOT = Path(__file__).resolve().parents[2]
LISTS_ITEM = ROOT / "items" / "skills" / "lists" / "item.json"


def _ab(item_id: str, suffix: str, action: str, collection: str) -> dict[str, object]:
    is_list = action == "collection.list"
    return {
        "id": f"{item_id}.{suffix}",
        "description": suffix,
        "about": "home",
        "effect": "looks" if is_list else "changes",
        "leaves": "no",
        "undo": "no" if is_list else "yes",
        "action": action,
        "collection": collection,
        "dedupe": action == "collection.add",
    }


def _make_item(item_id: str, collection: str) -> Item:
    return Item.model_validate(
        {
            "format": "homie.item/1",
            "id": item_id,
            "kind": "skill",
            "version": "1.0.0",
            "title": f"Test {collection}",
            "needs_parts": ["mic"],
            "collections": [collection],
            "abilities": [
                _ab(item_id, "add", "collection.add", collection),
                _ab(item_id, "list", "collection.list", collection),
                _ab(item_id, "remove", "collection.remove", collection),
                _ab(item_id, "update", "collection.update", collection),
                _ab(item_id, "clear", "collection.clear", collection),
            ],
        }
    )


def _exec(
    pair: tuple[Gate, Runner],
    target: tuple[str, Item, ItemAbilitiesItem],
    req_id: str,
    value: str = "",
    *,
    approve: bool = False,
) -> RunResult:
    gate, runner = pair
    home_id, item, ability = target
    digest = compute_payload_digest(item.id, ability.id, value, "")
    approval_id = ""
    if approve:
        approval_id = gate.issue_approval(
            ApprovalGrant(
                home_id=home_id,
                item_id=item.id,
                ability_id=ability.id,
                receiver="home",
                payload_digest=digest,
                expires_at=3000.0,
            )
        )
    decision = gate.decide(
        GateRequest(
            home_id=home_id,
            item_id=item.id,
            ability_id=ability.id,
            payload_digest=digest,
            patch_parts=("mic",),
            now_s=2000.0,
            private=False,
            after_outside_text=False,
            homie_can_undo=True,
            approval_id=approval_id,
        )
    )
    return runner.run(
        decision,
        ability,
        RunInput(
            home_id=home_id,
            item_id=item.id,
            request_id=req_id,
            payload_digest=digest,
            value=value,
            patch_id="p-1",
        ),
    )


def test_run_018_remove_update_clear_work_across_two_homes_and_collections() -> None:
    """018 R2/R6/CON-17: remove, update, clear isolate homes and require approval."""
    clock = FakeClock(2000.0)
    records = RecordsService(FakeStore(), clock)
    registry = Registry(records)
    shop, notes = _make_item("test.shop", "shopping"), _make_item("test.notes", "reminders")
    for home in ("home-a", "home-b"):
        for item in (shop, notes):
            registry.install(home, item)
            registry.switch_on(home, item.id)
    pair = (Gate(registry), Runner(records, registry, clock))
    ab, ab_n = {a.action: a for a in shop.abilities}, {a.action: a for a in notes.abilities}
    ha, hb = ("home-a", shop), ("home-b", shop)

    assert _exec(pair, (*ha, ab["collection.add"]), "r1", "milk").status == "done"
    assert _exec(pair, (*ha, ab["collection.add"]), "r2", "eggs").status == "done"
    assert _exec(pair, (*hb, ab["collection.add"]), "r1", "milk").status == "done"
    assert _exec(pair, ("home-a", notes, ab_n["collection.add"]), "n1", "call mom").status == "done"

    # Unapproved remove/update/clear are refused by Gate (Rule 6).
    assert _exec(pair, (*ha, ab["collection.update"]), "r3u", "milk => 2L milk").status == "refused"
    assert _exec(pair, (*ha, ab["collection.remove"]), "r4u", "eggs").status == "refused"
    assert _exec(pair, (*ha, ab["collection.clear"]), "r9a").status == "refused"

    upd = _exec(pair, (*ha, ab["collection.update"]), "r3", "milk => 2L milk", approve=True)
    rem = _exec(pair, (*ha, ab["collection.remove"]), "r4", "eggs", approve=True)
    assert (upd.status, upd.saved, rem.status, rem.saved) == ("done", "yes", "done", "yes")
    assert (
        _exec(pair, (*ha, ab["collection.remove"]), "r5", "eggs", approve=True).status == "failed"
    )
    assert (
        _exec(pair, (*ha, ab["collection.update"]), "r6", "x => y", approve=True).status == "failed"
    )
    assert _exec(pair, (*ha, ab["collection.update"]), "r7", "bad", approve=True).status == "failed"
    assert (
        _exec(pair, (*ha, ab["collection.update"]), "r7a", "2L milk => ", approve=True).status
        == "failed"
    )
    ambig = _exec(
        pair, (*ha, ab["collection.update"]), "r7b", "2L milk => tea => soap", approve=True
    )
    assert (ambig.status, ambig.reason) == ("failed", "not_an_entry")
    assert _exec(pair, (*ha, ab["collection.list"]), "r8").lines == ("2L milk",)
    assert _exec(pair, (*hb, ab["collection.list"]), "r8").lines == ("milk",)
    assert _exec(pair, ("home-a", notes, ab_n["collection.list"]), "n2").lines == ("call mom",)

    clr = _exec(pair, (*ha, ab["collection.clear"]), "r9", approve=True)
    assert (clr.status, clr.saved) == ("done", "yes")
    assert _exec(pair, (*ha, ab["collection.clear"]), "r10", approve=True).status == "failed"
    assert _exec(pair, (*hb, ab["collection.list"]), "r11").lines == ("milk",)


def test_run_018_fake_store_guards_stale_edit_delete_and_atomic_clear_failure() -> None:
    """018 R2: FakeStore refuses stale-revision edit/delete and keeps entries on clear error."""
    clock = FakeClock(2000.0)
    store = FakeStore()
    records = RecordsService(store, clock)
    out = records.add("home-a", "shopping", "milk", dedupe=False, receipt_id="r1")
    records.add("home-a", "shopping", "eggs", dedupe=False, receipt_id="r2")
    assert records.edit("home-a", "shopping", out.entry_id, "2L milk") is True

    # Stale expected_revision=1 must neither overwrite nor delete the revision-2 edit.
    stale_edit = storage_mod.EditRequest(
        "shopping", out.entry_id, "stale milk", now_s=2000.5, expected_revision=1
    )
    assert store.edit_entry("home-a", stale_edit, deadline_s=2.0) is False
    stale = storage_mod.DeleteRequest("shopping", out.entry_id, now_s=2001.0, expected_revision=1)
    assert store.delete_entry("home-a", stale, deadline_s=2.0) is False
    assert [e.value for e in records.read("home-a", "shopping")] == ["2L milk", "eggs"]

    assert records.find_target("home-a", "shopping", "collection.remove", "absent") == ""
    assert records.find_target("home-a", "shopping", "collection.update", "bad") == ""
    assert records.find_target("home-a", "shopping", "collection.update", "2L milk => ") == ""
    assert records.find_target("home-a", "shopping", "collection.add", "2L milk") == ""
    assert records.find_target("home-a", "shopping", "collection.remove", "eggs") != ""

    # Failing write during clear leaves all entries intact (zero partial deletion).
    store.fail_full = True
    with pytest.raises(StorageFullError):
        records.clear("home-a", "shopping")
    store.fail_full = False
    assert [e.value for e in records.read("home-a", "shopping")] == ["2L milk", "eggs"]


def test_run_018_lists_manifest_rejects_conversational_is_over_false_positives() -> None:
    """018 R6: Conversational 'is over' sentences do not match shopping add; groceries still do."""
    data = json.loads(LISTS_ITEM.read_text(encoding="utf-8"))
    item = Item.model_validate(data)
    add_ab = next(a for a in item.abilities if a.action == "collection.add")
    en_pat = next(p.pattern for p in add_ab.phrases if p.language == "en")
    for false_pos in (
        "the meeting is over",
        "the school meeting is over",
        "the party is over",
        "birthday party is over",
        "my patience is finished",
        "dinner is finished",
    ):
        assert re.match(en_pat, false_pos, flags=re.IGNORECASE) is None
    for real_item in ("milk is over", "shampoo is finished", "eggs have run out"):
        assert re.match(en_pat, real_item, flags=re.IGNORECASE) is not None
    by_action = {a.action: a for a in item.abilities}
    assert {"collection.remove", "collection.update", "collection.clear"} <= set(by_action)
    for act in ("collection.remove", "collection.update", "collection.clear"):
        assert by_action[act].undo == "no"
        assert {"en", "hi", "mr"} <= {p.language for p in by_action[act].phrases}


class _UnusedEngine(EnginePort):
    def burst(
        self, goal: Goal, perform: Perform, *, max_rounds: int, deadline_s: float
    ) -> BurstResult:
        del goal, perform, max_rounds, deadline_s
        raise AssertionError("direct job must not invoke the engine")


def test_run_018_direct_job_offers_once_only_for_clear_and_completes_direct_remove() -> None:
    """018 R2: Direct clear offers once-only approval; direct remove completes without waiting."""
    clock = FakeClock(2000.0)
    records = RecordsService(FakeStore(), clock)
    registry = Registry(records)
    shop = _make_item("test.shop", "shopping")
    registry.install("home-a", shop)
    registry.switch_on("home-a", shop.id)
    owners = PatchOwners(personal=False, people=("asha",), admin="admin")
    jobs = Jobs(
        JobParts(
            records=records,
            registry=registry,
            gate=Gate(registry),
            runner=Runner(records, registry, clock),
            engine=_UnusedEngine(),
            clock=clock,
            patch_present=lambda _h, _p: True,
            patch_owners=lambda _h, _p: owners,
        ),
        JobConfig(),
    )
    records.add("home-a", "shopping", "milk", dedupe=False, receipt_id="r1")
    records.add("home-a", "shopping", "eggs", dedupe=False, receipt_id="r2")

    # Direct non-mutating list completes immediately without waiting.
    lst = JobRequest(
        "home-a", "p-1", ("mic",), "req-lst", "en", "show list", direct=("test.shop.list", "")
    )
    assert jobs.start(lst).status == "finished"

    # Direct remove, update, and clear all require once-only phone approval (Rule 6).
    clear_title = "Clear all items in shopping list (including any added before approval)"
    for req_id, text, ab_id, val, title in (
        ("req-rem", "remove milk", "test.shop.remove", "milk", "Remove milk from shopping list"),
        (
            "req-upd",
            "update eggs => 6 eggs",
            "test.shop.update",
            "eggs => 6 eggs",
            "Update eggs => 6 eggs on shopping list",
        ),
        ("req-clr", "clear the list", "test.shop.clear", "", clear_title),
    ):
        req = JobRequest("home-a", "p-1", ("mic",), req_id, "en", text, direct=(ab_id, val))
        assert jobs.start(req).status == "waiting"
        pending = jobs.pending("home-a", person="admin")
        assert len(pending) == 1
        assert pending[0].offers == ["once"]
        assert pending[0].title == title
        done = jobs.answer(
            "home-a", pending[0].approval_id, yes=True, reply=ReplyOptions(person="admin")
        )
        assert done is not None
        assert done.status == "finished"
    assert records.read("home-a", "shopping") == []

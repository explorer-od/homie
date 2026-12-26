"""Tests for harness/runner: a send cut part way is reported uncertain, never repeated (RUN-3)."""

import pytest

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.gate import Gate, GateRequest, compute_payload_digest
from harness.ports.clock import FakeClock
from harness.ports.errors import PortTimeoutError
from harness.ports.storage import AppendRequest, FakeStore, WriteOutcome
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.runner import RunInput, Runner, RunResult, receipt_for

HOME = "home-alpha"
ITEM = "demo.col"
COLLECTION = "col-a"
PATCH = "patch-kitchen"
REQUEST = "r1"


class _CutStore(FakeStore):
    """Store whose first append times out, before or after its write is committed."""

    def __init__(self, *, commit_first: bool) -> None:
        super().__init__()
        self.commit_first = commit_first
        self.append_calls = 0

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        self.append_calls += 1
        if self.append_calls > 1:
            return super().append_entry(home_id, request, deadline_s=deadline_s)
        if self.commit_first:
            super().append_entry(home_id, request, deadline_s=deadline_s)
        raise PortTimeoutError(f"connection cut ({home_id}, {request.collection}, {deadline_s})")


def _add_ability() -> ItemAbilitiesItem:
    return ItemAbilitiesItem(
        id="demo.col.add", action="collection.add", collection=COLLECTION, dedupe=True
    )


def _send(runner: Runner, gate: Gate, clock: FakeClock, value: str) -> RunResult:
    ability = _add_ability()
    digest = compute_payload_digest(ITEM, ability.id, value)
    req = GateRequest(
        HOME,
        ("mic",),
        ITEM,
        ability.id,
        digest,
        clock.current,
        private=False,
        after_outside_text=False,
    )
    run_input = RunInput(HOME, ITEM, REQUEST, digest, value, patch_id=PATCH)
    return runner.run(gate.decide(req), ability, run_input)


@pytest.mark.parametrize("commit_first", [True, False], ids=["after_commit", "before_commit"])
def test_run3_cut_at_each_step_of_sending_is_uncertain_then_replay_keeps_one(
    *, commit_first: bool
) -> None:
    store = _CutStore(commit_first=commit_first)
    clock = FakeClock(100.0)
    records = RecordsService(store, clock)
    registry = Registry(records)
    gate = Gate(registry)
    runner = Runner(records, registry, clock)
    item = Item(
        format="homie.item/1",
        id=ITEM,
        kind="skill",
        version="1.0.0",
        title="Demo Collection",
        needs_parts=["mic"],
        collections=[COLLECTION],
        abilities=[_add_ability()],
    )
    registry.install(HOME, item)
    registry.switch_on(HOME, ITEM)

    cut = _send(runner, gate, clock, "soap")
    # Not done, not failed and not tried again by the runner on its own.
    assert cut.status == "uncertain"
    assert cut.reason == "timeout"
    assert store.append_calls == 1
    expected_entries = 1 if commit_first else 0
    assert len(store.list_entries(HOME, COLLECTION, deadline_s=1.0)) == expected_entries

    # The person's replay of the same request leaves exactly one entry with the same receipt.
    replay = _send(runner, gate, clock, "soap")
    receipt = receipt_for(HOME, PATCH, REQUEST)
    assert replay.status == "done"
    assert replay.receipt_id == receipt
    assert replay.added is not commit_first
    entries = store.list_entries(HOME, COLLECTION, deadline_s=1.0)
    assert [(e.value, e.receipt_id) for e in entries] == [("soap", receipt)]

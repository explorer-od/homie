"""Tests for harness/runner: one item snapshot is checked and run; a replayed undone add says so.

RUN-1: a replacement in the middle of a decision or a run never borrows another version's yes.
RUN-3: replaying an add after its undo is reported as undone, never as already on the list.
"""

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.gate import Gate, GateDecision, GateRequest, compute_payload_digest
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore, StoredEntry, UndoOutcome, WriteOutcome
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.runner import RunInput, Runner, receipt_for

HOME = "home-alpha"
ITEM = "demo.col"
ABILITY = "demo.col.act"


class _SpyRecords(RecordsService):
    """Records service that counts every collection call the runner makes."""

    def __init__(self, store: FakeStore, clock: FakeClock) -> None:
        super().__init__(store, clock)
        self.collection_calls: list[str] = []

    def add(
        self, home_id: str, collection: str, value: str, *, dedupe: bool, receipt_id: str
    ) -> WriteOutcome:
        self.collection_calls.append("add")
        return super().add(home_id, collection, value, dedupe=dedupe, receipt_id=receipt_id)

    def read(self, home_id: str, collection: str) -> list[StoredEntry]:
        self.collection_calls.append("read")
        return super().read(home_id, collection)

    def undo(self, home_id: str, receipt_id: str, *, collection: str = "") -> UndoOutcome:
        self.collection_calls.append("undo")
        return super().undo(home_id, receipt_id, collection=collection)


class _SwapAfterFind(Registry):
    """Registry that installs and switches on a same-ID replacement right after one read."""

    def __init__(self, records: RecordsService) -> None:
        super().__init__(records)
        self.replacement: Item | None = None

    def find(self, home_id: str, item_id: str) -> Item | None:
        found = super().find(home_id, item_id)
        replacement, self.replacement = self.replacement, None
        if replacement is not None:
            self.install(home_id, replacement)
            self.switch_on(home_id, item_id)
        return found


def _item(version: str, action: str, *, needs_parts: tuple[str, ...] = ("mic",)) -> Item:
    return Item(
        format="homie.item/1",
        id=ITEM,
        kind="skill",
        version=version,
        title="Demo Collection",
        needs_parts=list(needs_parts),
        collections=["col-a"],
        abilities=[
            ItemAbilitiesItem(id=ABILITY, action=action, collection="col-a", dedupe=True),
            ItemAbilitiesItem(id="demo.col.undo", action="collection.undo", collection="col-a"),
        ],
    )


def _setup() -> tuple[_SwapAfterFind, Gate, Runner, _SpyRecords, FakeClock]:
    clock = FakeClock(100.0)
    records = _SpyRecords(FakeStore(), clock)
    registry = _SwapAfterFind(records)
    return registry, Gate(registry), Runner(records, registry, clock), records, clock


def _decide(
    gate: Gate, now_s: float, ability_id: str = ABILITY, *, value: str = "", target: str = ""
) -> GateDecision:
    req = GateRequest(
        HOME,
        ("mic",),
        ITEM,
        ability_id,
        compute_payload_digest(ITEM, ability_id, value, target),
        now_s,
        private=True,
        patch_shared=False,
        after_outside_text=False,
    )
    return gate.decide(req)


def _input(
    request_id: str, ability_id: str = ABILITY, *, value: str = "", target: str = ""
) -> RunInput:
    digest = compute_payload_digest(ITEM, ability_id, value, target)
    return RunInput(HOME, ITEM, request_id, digest, value, target, patch_id="patch-1")


def test_run1_replacement_between_evaluation_and_decision_runs_nothing() -> None:
    registry, gate, runner, records, clock = _setup()
    registry.install(HOME, _item("1.0.0", "collection.add"))
    registry.switch_on(HOME, ITEM)
    # The gate reads the private add; a same-ID list is switched on before the decision is built.
    replacement = _item("1.0.1", "collection.list")
    registry.replacement = replacement
    decision = _decide(gate, clock.current)
    res = runner.run(decision, replacement.abilities[0], _input("r1"))
    assert res.status == "refused"
    assert records.collection_calls == []


def test_run1_replacement_between_check_and_ability_lookup_runs_nothing() -> None:
    registry, gate, runner, records, clock = _setup()
    # The gate says yes to version 2, whose needed parts the patch has working.
    approved = _item("2.0.0", "collection.add")
    registry.install(HOME, approved)
    registry.switch_on(HOME, ITEM)
    decision = _decide(gate, clock.current, value="Milk")
    assert decision.verdict == "yes"
    # Version 1, which needs a speaker the patch lacks, is installed again; version 2
    # returns just after the runner reads version 1, so the check would see version 2.
    older = _item("1.0.0", "collection.add", needs_parts=("speaker",))
    registry.install(HOME, older)
    registry.switch_on(HOME, ITEM)
    registry.replacement = approved
    res = runner.run(decision, older.abilities[0], _input("r1", value="Milk"))
    assert res.status == "refused"
    assert res.reason == "changed_item"
    assert records.collection_calls == []


def test_run3_replayed_add_after_its_undo_reports_undone() -> None:
    registry, gate, runner, records, clock = _setup()
    item = _item("1.0.0", "collection.add")
    registry.install(HOME, item)
    registry.switch_on(HOME, ITEM)
    add, undo = item.abilities
    first = runner.run(_decide(gate, clock.current, value="Milk"), add, _input("r1", value="Milk"))
    assert first.added
    target = first.receipt_id
    undone = runner.run(
        _decide(gate, clock.current, undo.id, target=target),
        undo,
        _input("r2", undo.id, target=target),
    )
    assert undone.status == "done"
    # The same add request comes again: it is not on the list, and the result says it was undone.
    replay = runner.run(_decide(gate, clock.current, value="Milk"), add, _input("r1", value="Milk"))
    assert replay.status == "done"
    assert replay.reason == "undone"
    assert not replay.added
    assert replay.receipt_id == receipt_for(HOME, "patch-1", "r1")
    assert records.read(HOME, "col-a") == []
    # A real duplicate from a fresh request still says the entry is already there.
    runner.run(_decide(gate, clock.current, value="Milk"), add, _input("r3", value="Milk"))
    dup = runner.run(_decide(gate, clock.current, value="Milk"), add, _input("r4", value="Milk"))
    assert dup.reason == "exists"

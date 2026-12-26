"""Tests for harness/runner: a decision covers only the item version the gate reviewed (RUN-1)."""

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.gate import Gate, GateDecision, GateRequest, compute_payload_digest
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore, StoredEntry, UndoOutcome, WriteOutcome
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.runner import RunInput, Runner

HOME = "home-alpha"
ITEM = "demo.col"
ABILITY = "demo.col.add"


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


def _item(version: str, action: str) -> Item:
    return Item(
        format="homie.item/1",
        id=ITEM,
        kind="skill",
        version=version,
        title="Demo Collection",
        needs_parts=["mic"],
        collections=["col-a"],
        abilities=[ItemAbilitiesItem(id=ABILITY, action=action, collection="col-a")],
    )


def _decide(gate: Gate, now_s: float) -> tuple[GateDecision, str]:
    digest = compute_payload_digest(ITEM, ABILITY, "approved")
    req = GateRequest(
        HOME, ("mic",), ITEM, ABILITY, digest, now_s, private=False, after_outside_text=False
    )
    return gate.decide(req), digest


def test_run1_reenabled_replacement_requires_new_decision() -> None:
    store = FakeStore()
    clock = FakeClock(100.0)
    records = _SpyRecords(store, clock)
    registry = Registry(records)
    gate = Gate(registry)
    runner = Runner(records, registry, clock)
    registry.install(HOME, _item("1.0.0", "collection.add"))
    registry.switch_on(HOME, ITEM)
    old_decision, digest = _decide(gate, clock.current)
    assert old_decision.verdict == "yes"

    # The item is replaced by one whose ability now lists, and the replacement is switched on.
    changed = _item("1.0.1", "collection.list")
    registry.install(HOME, changed)
    registry.switch_on(HOME, ITEM)
    stale = runner.run(
        old_decision, changed.abilities[0], RunInput(HOME, ITEM, "r1", digest, "approved")
    )
    assert stale.status == "refused"
    assert stale.reason == "changed_item"
    assert records.collection_calls == []

    # A decision made after the change covers the item as it is now.
    new_decision, digest = _decide(gate, clock.current)
    fresh = runner.run(
        new_decision, changed.abilities[0], RunInput(HOME, ITEM, "r2", digest, "approved")
    )
    assert fresh.status == "done"
    assert fresh.reason == "listed"
    assert records.collection_calls == ["read"]


def test_run1_decision_without_item_digest_is_refused() -> None:
    clock = FakeClock(100.0)
    records = _SpyRecords(FakeStore(), clock)
    registry = Registry(records)
    gate = Gate(registry)
    runner = Runner(records, registry, clock)
    item = _item("1.0.0", "collection.add")
    registry.install(HOME, item)
    registry.switch_on(HOME, ITEM)
    decision, digest = _decide(gate, clock.current)
    # The same yes with its item digest blanked or altered no longer runs anything.
    for item_digest in ("", "0" * 64):
        unbound = GateDecision(
            decision.verdict,
            decision.reason,
            decision.home_id,
            decision.item_id,
            decision.ability_id,
            decision.payload_digest,
            decision.decided_at,
            decision.decision_id,
            item_digest,
        )
        res = runner.run(unbound, item.abilities[0], RunInput(HOME, ITEM, "r1", digest, "approved"))
        assert res.status == "refused"
        assert res.reason == "changed_item"
    assert records.collection_calls == []

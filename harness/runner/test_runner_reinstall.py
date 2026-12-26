"""Tests for harness/runner: removing and reinstalling an item keeps the person's data (REG-4)."""

from dataclasses import dataclass

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.gate import Gate, GateRequest, compute_payload_digest
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.runner import RunInput, Runner, RunResult

HOME = "home-alpha"
ITEM = "demo.col"
COLLECTION = "col-a"


def _item() -> Item:
    return Item(
        format="homie.item/1",
        id=ITEM,
        kind="skill",
        version="1.0.0",
        title="Demo Collection",
        needs_parts=["mic"],
        collections=[COLLECTION],
        abilities=[
            ItemAbilitiesItem(
                id="demo.col.add", action="collection.add", collection=COLLECTION, dedupe=True
            ),
            ItemAbilitiesItem(id="demo.col.list", action="collection.list", collection=COLLECTION),
        ],
    )


@dataclass(frozen=True)
class _Rig:
    """One home's runner, gate and clock over the same records."""

    runner: Runner
    gate: Gate
    clock: FakeClock

    def run(self, ability: ItemAbilitiesItem, request_id: str, value: str = "") -> RunResult:
        digest = compute_payload_digest(ITEM, ability.id, value)
        req = GateRequest(
            HOME,
            ("mic",),
            ITEM,
            ability.id,
            digest,
            self.clock.current,
            private=False,
            after_outside_text=False,
        )
        run_input = RunInput(HOME, ITEM, request_id, digest, value, patch_id="patch-kitchen")
        return self.runner.run(self.gate.decide(req), ability, run_input)


def test_reg4_remove_reinstall_compare_keeps_collection_and_receipts() -> None:
    store = FakeStore()
    clock = FakeClock(100.0)
    records = RecordsService(store, clock)
    registry = Registry(records)
    rig = _Rig(Runner(records, registry, clock), Gate(registry), clock)
    item = _item()
    add_ab, list_ab = item.abilities
    registry.install(HOME, item)
    registry.switch_on(HOME, ITEM)

    added = [rig.run(add_ab, f"r-{v}", v) for v in ("soap", "towels")]
    assert [r.status for r in added] == ["done", "done"]
    assert all(r.added for r in added)
    before = store.list_entries(HOME, COLLECTION, deadline_s=1.0)
    assert [e.value for e in before] == ["soap", "towels"]
    assert [e.receipt_id for e in before] == [r.receipt_id for r in added]

    assert registry.remove(HOME, ITEM) is True
    assert registry.is_enabled(HOME, ITEM) is False
    registry.install(HOME, item)
    assert registry.is_enabled(HOME, ITEM) is False
    registry.switch_on(HOME, ITEM)

    # The same entries, with the same receipts, are still there after the round trip.
    after = store.list_entries(HOME, COLLECTION, deadline_s=1.0)
    assert after == before
    listed = rig.run(list_ab, "r-list")
    assert listed.status == "done"
    assert listed.lines == ("soap", "towels")

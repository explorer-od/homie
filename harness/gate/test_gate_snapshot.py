"""Tests for harness/gate: a decision uses the one item version it read (GATE-4, GATE-6)."""

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.gate import ApprovalGrant, Gate, GateRequest, compute_payload_digest
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry

HOME = "home-alpha"
ITEM = "demo.col"
ABILITY = "demo.col.act"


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


def _request(*, after_outside_text: bool = False, approval_id: str = "") -> GateRequest:
    # Private, asked at the person's own patch: an add may be saved, a list never read back.
    return GateRequest(
        HOME,
        ("mic",),
        ITEM,
        ABILITY,
        compute_payload_digest(ITEM, ABILITY, "approved"),
        100.0,
        private=True,
        patch_shared=False,
        after_outside_text=after_outside_text,
        approval_id=approval_id,
    )


def test_gate6_replacement_during_evaluation_never_gets_the_old_verdict() -> None:
    registry = _SwapAfterFind(RecordsService(FakeStore(), FakeClock(100.0)))
    gate = Gate(registry)
    evaluated_digest = registry.install(HOME, _item("1.0.0", "collection.add"))
    registry.switch_on(HOME, ITEM)
    # A same-ID replacement whose ability lists is switched on just after the gate reads the add.
    replacement = _item("1.0.1", "collection.list")
    registry.replacement = replacement
    decision = gate.decide(_request())
    assert registry.digest(HOME, ITEM) != evaluated_digest
    # The decision names the version it evaluated, and the change in the middle is refused.
    assert decision.item_digest == evaluated_digest
    assert decision.verdict == "no"
    assert decision.reason == "changed_item"
    # Asked again, the gate reviews the replacement itself: a private list is not read back.
    again = gate.decide(_request())
    assert again.item_digest == registry.digest(HOME, ITEM)
    assert again.verdict == "no"
    assert again.reason == "private_to_phone"


def test_gate4_replacement_during_evaluation_does_not_use_up_its_approval() -> None:
    registry = _SwapAfterFind(RecordsService(FakeStore(), FakeClock(100.0)))
    gate = Gate(registry)
    registry.install(HOME, _item("1.0.0", "collection.add"))
    registry.switch_on(HOME, ITEM)
    # The person approves the next version, which is installed and switched on first.
    approved = _item("1.0.1", "collection.add")
    registry.install(HOME, approved)
    registry.switch_on(HOME, ITEM)
    grant = ApprovalGrant(
        HOME, ITEM, ABILITY, "home", compute_payload_digest(ITEM, ABILITY, "approved"), 200.0
    )
    approval_id = gate.issue_approval(grant)
    # The old version is put back; the approved one returns just after the gate reads the old.
    registry.install(HOME, _item("1.0.0", "collection.add"))
    registry.switch_on(HOME, ITEM)
    registry.replacement = approved
    raced = gate.decide(_request(after_outside_text=True, approval_id=approval_id))
    assert raced.verdict == "no"
    assert raced.reason == "changed_item"
    # The approval was for the version installed now, so it still covers one request.
    fresh = gate.decide(_request(after_outside_text=True, approval_id=approval_id))
    assert fresh.verdict == "yes"
    assert fresh.item_digest == registry.digest(HOME, ITEM)

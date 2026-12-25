"""Tests for harness/gate (GATE-1 through GATE-7)."""

from typing import Literal

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.gate import Gate, GateRequest
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry


def _item(
    item_id: str,
    *,
    kind: Literal["skill", "guide", "mcp", "pack", "part"] = "skill",
    forbidden: list[Literal["equipment", "gas", "locks", "money"]] | None = None,
) -> Item:
    return Item(
        format="homie.item/1",
        id=item_id,
        kind=kind,
        version="1.0.0",
        title=item_id,
        needs_parts=["mic"],
        forbidden_domains=forbidden or [],
        abilities=[ItemAbilitiesItem(id=f"{item_id}.add", action="collection.add")],
    )


def _setup() -> tuple[Registry, Gate]:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    registry = Registry(records)
    return registry, Gate(registry)


def test_gate1_equipment_gas_locks_and_money_are_always_refused() -> None:
    registry, gate = _setup()
    for domain in ("equipment", "gas", "locks", "money"):
        item_id = f"bad.{domain}"
        registry.install("home-alpha", _item(item_id, forbidden=[domain]))
        registry.switch_on("home-alpha", item_id)
        approval = gate.issue_approval("home-alpha", "home", "d1", expires_at=500.0)
        req = GateRequest(
            home_id="home-alpha",
            patch_parts=("mic",),
            item_id=item_id,
            ability_id=f"{item_id}.add",
            payload_digest="d1",
            now_s=100.0,
            approval_id=approval,
        )
        decision = gate.decide(req)
        assert decision.verdict == "no"
        assert decision.reason == "forbidden_domain"


def test_gate2_anything_not_listed_is_refused() -> None:
    registry, gate = _setup()
    registry.install("home-alpha", _item("demo.list"))
    # Disabled item refused.
    req = GateRequest("home-alpha", ("mic",), "demo.list", "demo.list.add", "d1", 100.0)
    assert gate.decide(req).verdict == "no"

    registry.switch_on("home-alpha", "demo.list")
    # Allowed on home-alpha with mic; refused on home-beta, missing part, or unknown ability.
    assert gate.decide(req).verdict == "yes"
    assert (
        gate.decide(
            GateRequest("home-beta", ("mic",), "demo.list", "demo.list.add", "d1", 100.0)
        ).verdict
        == "no"
    )
    assert (
        gate.decide(
            GateRequest("home-alpha", ("light",), "demo.list", "demo.list.add", "d1", 100.0)
        ).verdict
        == "no"
    )
    assert (
        gate.decide(
            GateRequest("home-alpha", ("mic",), "demo.list", "demo.list.unknown", "d1", 100.0)
        ).verdict
        == "no"
    )


def test_gate3_private_at_shared_patch_goes_to_phone_unless_shared() -> None:
    registry, gate = _setup()
    registry.install("home-alpha", _item("demo.list"))
    registry.switch_on("home-alpha", "demo.list")

    shared = GateRequest(
        "home-alpha", ("mic",), "demo.list", "demo.list.add", "d1", 100.0, private=True
    )
    assert gate.decide(shared).verdict == "no"
    assert gate.decide(shared).reason == "private_to_phone"

    allowed = GateRequest(
        "home-alpha",
        ("mic",),
        "demo.list",
        "demo.list.add",
        "d1",
        100.0,
        private=True,
        shared_this_answer=True,
    )
    assert gate.decide(allowed).verdict == "yes"


def test_gate4_approval_covers_exact_payload_receiver_once_before_expiry() -> None:
    registry, gate = _setup()
    registry.install("home-alpha", _item("demo.mcp", kind="mcp"))
    registry.switch_on("home-alpha", "demo.mcp")

    approval = gate.issue_approval("home-alpha", "target-1", "digest-exact", expires_at=200.0)
    # Wrong payload, wrong receiver, wrong home, or expired all stay "ask".
    for bad in [
        GateRequest(
            "home-alpha",
            ("mic",),
            "demo.mcp",
            "demo.mcp.add",
            "digest-other",
            150.0,
            approval_id=approval,
            receiver="target-1",
        ),
        GateRequest(
            "home-alpha",
            ("mic",),
            "demo.mcp",
            "demo.mcp.add",
            "digest-exact",
            150.0,
            approval_id=approval,
            receiver="target-2",
        ),
        GateRequest(
            "home-alpha",
            ("mic",),
            "demo.mcp",
            "demo.mcp.add",
            "digest-exact",
            250.0,
            approval_id=approval,
            receiver="target-1",
        ),
    ]:
        assert gate.decide(bad).verdict == "ask"

    good = GateRequest(
        "home-alpha",
        ("mic",),
        "demo.mcp",
        "demo.mcp.add",
        "digest-exact",
        150.0,
        approval_id=approval,
        receiver="target-1",
    )
    assert gate.decide(good).verdict == "yes"
    # Second use of the same approval is refused (asks again).
    assert gate.decide(good).verdict == "ask"


def test_gate5_after_outside_text_any_change_needs_approval() -> None:
    registry, gate = _setup()
    registry.install("home-alpha", _item("demo.list"))
    registry.switch_on("home-alpha", "demo.list")

    req = GateRequest(
        "home-alpha", ("mic",), "demo.list", "demo.list.add", "d1", 100.0, after_outside_text=True
    )
    assert gate.decide(req).verdict == "ask"


def test_gate6_no_item_can_widen_a_permission() -> None:
    registry, gate = _setup()
    registry.install("home-alpha", _item("demo.list"))
    # Even with an approval, an unenabled item cannot execute.
    approval = gate.issue_approval("home-alpha", "home", "d1", expires_at=500.0)
    req = GateRequest(
        "home-alpha", ("mic",), "demo.list", "demo.list.add", "d1", 100.0, approval_id=approval
    )
    assert gate.decide(req).verdict == "no"


def test_gate7_identical_inputs_give_identical_decision() -> None:
    registry, gate = _setup()
    registry.install("home-alpha", _item("demo.list"))
    registry.switch_on("home-alpha", "demo.list")
    req = GateRequest("home-alpha", ("mic",), "demo.list", "demo.list.add", "d1", 100.0)
    assert gate.decide(req) == gate.decide(req)

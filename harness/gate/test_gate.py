"""Tests for harness/gate (GATE-1 through GATE-7)."""

from typing import Literal

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate import gate as gate_mod
from harness.gate.gate import Gate, GateRequest
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry

_ToolEffect = Literal["looks", "changes", "forbidden"]


def _item(
    item_id: str,
    *,
    kind: Literal["skill", "guide", "mcp", "pack", "part"] = "skill",
    action: str = "collection.add",
) -> Item:
    return Item(
        format="homie.item/1",
        id=item_id,
        kind=kind,
        version="1.0.0",
        title=item_id,
        needs_parts=["mic"],
        abilities=[ItemAbilitiesItem(id=f"{item_id}.act", action=action)],
    )


def _setup() -> tuple[Registry, Gate]:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    registry = Registry(records)
    return registry, Gate(registry)


def test_gate1_equipment_gas_locks_and_money_are_always_refused() -> None:
    registry, gate = _setup()
    unsafe_actions: tuple[tuple[str, Literal["skill", "mcp"]], ...] = (
        ("equipment.start", "skill"),
        ("gas.open", "mcp"),
        ("locks.unlock", "skill"),
        ("money.transfer", "mcp"),
    )
    for action, kind in unsafe_actions:
        item_id = f"bad.{action}"
        registry.install("home-alpha", _item(item_id, kind=kind, action=action))
        registry.switch_on("home-alpha", item_id)
        approval = gate.issue_approval(
            gate_mod.ApprovalGrant("home-alpha", item_id, f"{item_id}.act", "home", "d1", 500.0)
        )
        req = GateRequest(
            home_id="home-alpha",
            patch_parts=("mic",),
            item_id=item_id,
            ability_id=f"{item_id}.act",
            payload_digest="d1",
            now_s=100.0,
            private=False,
            after_outside_text=False,
            approval_id=approval,
        )
        decision = gate.decide(req)
        assert decision.verdict == "no"
        assert decision.reason == "forbidden_action"


def test_gate2_anything_not_listed_is_refused() -> None:
    registry, gate = _setup()
    registry.install("home-alpha", _item("demo.list"))
    req = GateRequest(
        "home-alpha",
        ("mic",),
        "demo.list",
        "demo.list.act",
        "d1",
        100.0,
        private=False,
        after_outside_text=False,
    )
    assert gate.decide(req).verdict == "no"

    registry.switch_on("home-alpha", "demo.list")
    assert gate.decide(req).verdict == "yes"
    # Missing privacy/outside-text facts fail closed (GATE-2 / GATE-3).
    missing_facts = GateRequest("home-alpha", ("mic",), "demo.list", "demo.list.act", "d1", 100.0)
    assert gate.decide(missing_facts).verdict == "no"
    assert gate.decide(missing_facts).reason == "missing_fact"
    for bad in [
        GateRequest(
            "home-beta",
            ("mic",),
            "demo.list",
            "demo.list.act",
            "d1",
            100.0,
            private=False,
            after_outside_text=False,
        ),
        GateRequest(
            "home-alpha",
            ("light",),
            "demo.list",
            "demo.list.act",
            "d1",
            100.0,
            private=False,
            after_outside_text=False,
        ),
        GateRequest(
            "home-alpha",
            ("mic",),
            "demo.list",
            "demo.list.unknown",
            "d1",
            100.0,
            private=False,
            after_outside_text=False,
        ),
    ]:
        assert gate.decide(bad).verdict == "no"


def test_gate3_private_at_shared_patch_goes_to_phone_unless_shared() -> None:
    registry, gate = _setup()
    registry.install("home-alpha", _item("demo.list", action="collection.add"))
    registry.switch_on("home-alpha", "demo.list")
    registry.install("home-alpha", _item("demo.read", action="collection.list"))
    registry.switch_on("home-alpha", "demo.read")

    shared = GateRequest(
        "home-alpha",
        ("mic",),
        "demo.list",
        "demo.list.act",
        "d1",
        100.0,
        private=True,
        after_outside_text=False,
    )
    assert gate.decide(shared).verdict == "no"
    assert gate.decide(shared).reason == "private_to_phone"

    # Even a personal patch (patch_shared=False) may save private data, never read it back.
    personal_save = GateRequest(
        "home-alpha",
        ("mic",),
        "demo.list",
        "demo.list.act",
        "d1",
        100.0,
        private=True,
        patch_shared=False,
        after_outside_text=False,
    )
    assert gate.decide(personal_save).verdict == "yes"
    personal_read = GateRequest(
        "home-alpha",
        ("mic",),
        "demo.read",
        "demo.read.act",
        "d1",
        100.0,
        private=True,
        patch_shared=False,
        after_outside_text=False,
    )
    assert gate.decide(personal_read).verdict == "no"
    assert gate.decide(personal_read).reason == "private_to_phone"

    allowed = GateRequest(
        "home-alpha",
        ("mic",),
        "demo.list",
        "demo.list.act",
        "d1",
        100.0,
        private=True,
        shared_this_answer=True,
        after_outside_text=False,
    )
    assert gate.decide(allowed).verdict == "yes"


def _mcp_request(approval_id: str) -> GateRequest:
    """The one request an approval for demo.mcp add, payload d-ok, receiver t1 covers."""
    return GateRequest(
        "home-alpha",
        ("mic",),
        "demo.mcp",
        "demo.mcp.add",
        "d-ok",
        150.0,
        private=False,
        patch_shared=True,
        after_outside_text=False,
        approval_id=approval_id,
        receiver="t1",
    )


def test_gate4_approval_covers_exact_payload_receiver_once_before_expiry() -> None:
    registry, gate = _setup()
    mcp_item = Item(
        format="homie.item/1",
        id="demo.mcp",
        kind="mcp",
        version="1.0.0",
        title="demo.mcp",
        needs_parts=["mic"],
        abilities=[
            ItemAbilitiesItem(id="demo.mcp.add", action="collection.add"),
            ItemAbilitiesItem(id="demo.mcp.undo", action="collection.undo"),
        ],
    )
    for home in ("home-alpha", "home-beta"):
        registry.install(home, mcp_item)
        registry.switch_on(home, "demo.mcp")
    registry.install("home-alpha", _item("other.mcp", kind="mcp"))
    registry.switch_on("home-alpha", "other.mcp")

    grant = gate_mod.ApprovalGrant("home-alpha", "demo.mcp", "demo.mcp.add", "t1", "d-ok", 200.0)
    apr = gate.issue_approval(grant)
    bad_cases = [
        ("home-alpha", "demo.mcp", "demo.mcp.add", "d-other", 150.0, "t1"),
        ("home-alpha", "demo.mcp", "demo.mcp.add", "d-ok", 150.0, "t2"),
        ("home-beta", "demo.mcp", "demo.mcp.add", "d-ok", 150.0, "t1"),
        ("home-alpha", "demo.mcp", "demo.mcp.undo", "d-ok", 150.0, "t1"),
        ("home-alpha", "other.mcp", "other.mcp.act", "d-ok", 150.0, "t1"),
        ("home-alpha", "demo.mcp", "demo.mcp.add", "d-ok", 250.0, "t1"),
    ]
    facts = {"private": False, "patch_shared": True, "after_outside_text": False}
    for home, iid, aid, digest, now_s, rcv in bad_cases:
        req = GateRequest(
            home, ("mic",), iid, aid, digest, now_s, **facts, approval_id=apr, receiver=rcv
        )
        assert gate.decide(req).verdict == "ask"

    good = _mcp_request(apr)
    assert gate.decide(good).verdict == "yes"
    assert gate.decide(good).verdict == "ask"

    # An approval covers the item as it was approved: a changed item installed since is not covered.
    later = gate.issue_approval(grant)
    changed = mcp_item.model_copy(update={"version": "1.0.1", "title": "demo.mcp changed"})
    registry.install("home-alpha", changed)
    registry.switch_on("home-alpha", "demo.mcp")
    assert gate.decide(_mcp_request(later)).verdict == "ask"


def test_gate5_after_outside_text_any_change_needs_approval() -> None:
    registry, gate = _setup()
    registry.install("home-alpha", _item("demo.list"))
    registry.switch_on("home-alpha", "demo.list")

    req = GateRequest(
        "home-alpha",
        ("mic",),
        "demo.list",
        "demo.list.act",
        "d1",
        100.0,
        private=False,
        after_outside_text=True,
    )
    assert gate.decide(req).verdict == "ask"


def test_gate6_no_item_can_widen_a_permission() -> None:
    registry, gate = _setup()
    registry.install("home-alpha", _item("demo.list"))
    approval = gate.issue_approval(
        gate_mod.ApprovalGrant("home-alpha", "demo.list", "demo.list.act", "home", "d1", 500.0)
    )
    req = GateRequest(
        "home-alpha",
        ("mic",),
        "demo.list",
        "demo.list.act",
        "d1",
        100.0,
        private=False,
        after_outside_text=False,
        approval_id=approval,
    )
    assert gate.decide(req).verdict == "no"


def test_gate7_identical_inputs_give_identical_decision() -> None:
    registry, gate = _setup()
    registry.install("home-alpha", _item("demo.list"))
    registry.switch_on("home-alpha", "demo.list")
    digest = gate_mod.compute_payload_digest("demo.list", "demo.list.act", "x")
    req = GateRequest(
        "home-alpha",
        ("mic",),
        "demo.list",
        "demo.list.act",
        digest,
        100.0,
        private=False,
        after_outside_text=False,
    )
    first = gate.decide(req)
    second = gate.decide(req)
    assert first == second
    assert first.decision_id
    assert first.decision_id != second.decision_id


def test_gate6_decision_names_the_item_version_it_reviewed() -> None:
    registry, gate = _setup()
    first_digest = registry.install("home-alpha", _item("demo.list"))
    registry.switch_on("home-alpha", "demo.list")
    digest = gate_mod.compute_payload_digest("demo.list", "demo.list.act", "x")
    req = GateRequest(
        "home-alpha",
        ("mic",),
        "demo.list",
        "demo.list.act",
        digest,
        100.0,
        private=False,
        after_outside_text=False,
    )
    first = gate.decide(req)
    assert first.item_digest == first_digest
    # A replacement switched on gets decisions that name its own version, not the old one.
    changed = _item("demo.list").model_copy(update={"version": "1.0.1"})
    second_digest = registry.install("home-alpha", changed)
    registry.switch_on("home-alpha", "demo.list")
    second = gate.decide(req)
    assert second_digest != first_digest
    assert second.item_digest == second_digest


SAFE_FACTS = {"about": "home", "effect": "looks", "leaves": "no", "undo": "unstated"}


def _tool_verdict(
    facts: dict[str, str],
    *,
    action: str = "tool.call",
    homie_can_undo: bool | None = None,
    reviewed_tools: dict[tuple[str, str], _ToolEffect] | None = None,
) -> str:
    registry, _ = _setup()
    ability = ItemAbilitiesItem.model_validate({"id": "demo.shop.find", "action": action, **facts})
    item = _item("demo.shop").model_copy(update={"abilities": [ability]})
    registry.install("home-alpha", item)
    registry.switch_on("home-alpha", item.id)
    eff: _ToolEffect = "changes" if facts.get("effect") == "changes" else "looks"
    fallback: dict[tuple[str, str], _ToolEffect] = {} if "tool" in facts else {("", ""): eff}
    tools = fallback if reviewed_tools is None else reviewed_tools
    gate = Gate(registry, reviewed_tools=tools)
    base = ("home-alpha", ("mic",), item.id, ability.id, "d1", 100.0)
    if homie_can_undo is None:
        return gate.decide(GateRequest(*base, private=False, after_outside_text=False)).verdict
    req = GateRequest(*base, private=False, after_outside_text=False, homie_can_undo=homie_can_undo)
    return gate.decide(req).verdict


def test_gate2_a_tool_that_stays_home_and_changes_nothing_runs_when_asked_for() -> None:
    assert _tool_verdict(SAFE_FACTS) == "yes"
    assert _tool_verdict(SAFE_FACTS | {"effect": "changes", "undo": "yes"}) == "ask"
    assert (
        _tool_verdict(SAFE_FACTS | {"effect": "changes", "undo": "yes"}, homie_can_undo=True)
        == "yes"
    )


def test_gate2_anything_leaving_the_home_or_unstated_asks_first() -> None:
    unsafe = (
        {"leaves": "yes"},
        {"leaves": "unstated"},
        {"about": "unstated"},
        {"about": "person"},
        {"effect": "unstated"},
        {"effect": "changes", "undo": "no"},
        {"effect": "changes", "undo": "unstated"},
    )
    for change in unsafe:
        assert _tool_verdict(SAFE_FACTS | change) == "ask", change
    assert _tool_verdict({}) == "ask"
    assert _tool_verdict({"leaves": "yes"}, action="collection.add") == "ask"
    assert _tool_verdict({}, action="collection.add") == "yes"


def test_gate2_a_receiver_named_while_nothing_is_said_to_leave_asks_first() -> None:
    for facts in (SAFE_FACTS, SAFE_FACTS | {"effect": "changes", "undo": "yes"}):
        assert _tool_verdict(facts | {"receiver": "demo.shop"}) == "ask"
    assert _tool_verdict({"receiver": "demo.shop"}, action="collection.add") == "ask"

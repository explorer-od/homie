"""More tests for harness/gate: stored flags, private answers, approvals and item claims."""

import math
from typing import Any, Literal

import pytest

from contracts.generated.homie_item_1 import Item
from harness.gate.gate import ApprovalGrant, Gate, GateRequest, compute_payload_digest
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry

_ToolEffect = Literal["looks", "changes", "forbidden"]

_HOME = "home-alpha"


def _item(
    item_id: str,
    kind: str,
    actions: dict[str, str],
    ability_claims: dict[str, Any] | None = None,
    **extra: Any,
) -> Item:
    claims = ability_claims or {}
    abilities = [{"id": a, "action": action, **claims} for a, action in actions.items()]
    return Item.model_validate(
        {
            "format": "homie.item/1",
            "id": item_id,
            "kind": kind,
            "version": "1.0.0",
            "title": item_id,
            "needs_parts": ["mic"],
            "abilities": abilities,
            **extra,
        }
    )


def _setup(
    *items: Item, reviewed_tools: dict[tuple[str, str], _ToolEffect] | None = None
) -> tuple[Registry, Gate, RecordsService]:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    registry = Registry(records)
    for item in items:
        registry.install(_HOME, item)
        assert registry.switch_on(_HOME, item.id)
    return registry, Gate(registry, reviewed_tools=reviewed_tools), records


def _request(item_id: str, ability_id: str, **facts: Any) -> GateRequest:
    given: dict[str, Any] = {"payload_digest": "d1", "now_s": 100.0, "private": False}
    given |= {"after_outside_text": False} | facts
    return GateRequest(_HOME, ("mic",), item_id, ability_id, **given)


def test_reg3_gate_asks_for_an_mcp_whose_stored_flag_was_turned_off() -> None:
    _, gate, records = _setup(_item("demo.mcp", "mcp", {"demo.mcp.add": "collection.add"}))
    raw = records.get_kv(_HOME, "registry", "demo.mcp")
    assert raw is not None
    assert '"ask_each_time": true' in raw
    changed = raw.replace('"ask_each_time": true', '"ask_each_time": false')
    records.put_kv(_HOME, "registry", "demo.mcp", changed)

    decision = Gate(Registry(records)).decide(_request("demo.mcp", "demo.mcp.add"))
    assert (decision.verdict, decision.reason) == ("ask", "needs_approval")
    assert gate.decide(_request("demo.mcp", "demo.mcp.add")).verdict == "ask"


def test_reg3_mcp_that_calls_its_tools_read_only_still_asks() -> None:
    hint = {"annotations": {"readOnlyHint": True}}
    actions = {"demo.mcp.add": "collection.add"}
    item = _item("demo.mcp", "mcp", actions, hint, read_only=True, **hint)
    assert item.model_dump()["abilities"][0]["annotations"] == {"readOnlyHint": True}
    registry, gate, _ = _setup(item)

    assert registry.requires_ask(_HOME, "demo.mcp")
    decision = gate.decide(_request("demo.mcp", "demo.mcp.add"))
    assert (decision.verdict, decision.reason) == ("ask", "needs_approval")


def test_gate3_one_shared_answer_reads_at_a_shared_patch_but_never_at_a_personal_one() -> None:
    _, gate, _ = _setup(_item("demo.read", "skill", {"demo.read.act": "collection.list"}))
    one_answer = {"private": True, "shared_this_answer": True}

    shared = gate.decide(_request("demo.read", "demo.read.act", **one_answer))
    assert (shared.verdict, shared.reason) == ("yes", "allowed")

    not_shared = gate.decide(_request("demo.read", "demo.read.act", private=True))
    assert (not_shared.verdict, not_shared.reason) == ("no", "private_to_phone")
    for answer in ({"private": True}, one_answer):
        personal = gate.decide(_request("demo.read", "demo.read.act", patch_shared=False, **answer))
        assert (personal.verdict, personal.reason) == ("no", "private_to_phone")


def test_gate4_an_approval_for_one_payload_does_not_cover_one_letter_changed() -> None:
    _, gate, _ = _setup(_item("demo.mcp", "mcp", {"demo.mcp.add": "collection.add"}))
    approved = compute_payload_digest("demo.mcp", "demo.mcp.add", "shampoo")
    changed = compute_payload_digest("demo.mcp", "demo.mcp.add", "shampoO")
    assert approved != changed
    grant = ApprovalGrant(_HOME, "demo.mcp", "demo.mcp.add", "home", approved, 200.0)
    approval = gate.issue_approval(grant)

    one_letter = _request("demo.mcp", "demo.mcp.add", payload_digest=changed, approval_id=approval)
    assert gate.decide(one_letter).verdict == "ask"
    exact = _request("demo.mcp", "demo.mcp.add", payload_digest=approved, approval_id=approval)
    assert gate.decide(exact).verdict == "yes"


def test_gate4_an_approval_still_works_at_its_expiry_time_and_not_after() -> None:
    _, gate, _ = _setup(_item("demo.mcp", "mcp", {"demo.mcp.add": "collection.add"}))
    grant = ApprovalGrant(_HOME, "demo.mcp", "demo.mcp.add", "home", "d1", 200.0)
    late, on_time = gate.issue_approval(grant), gate.issue_approval(grant)

    just_after = math.nextafter(200.0, math.inf)
    expired = _request("demo.mcp", "demo.mcp.add", now_s=just_after, approval_id=late)
    assert gate.decide(expired).verdict == "ask"
    at_expiry = _request("demo.mcp", "demo.mcp.add", now_s=200.0, approval_id=on_time)
    assert gate.decide(at_expiry).verdict == "yes"
    assert gate.decide(at_expiry).verdict == "ask"


@pytest.mark.parametrize("ability", ["demo.list.add", "demo.list.undo"])
def test_gate5_after_outside_text_add_and_undo_ask_and_one_approval_covers_one_use(
    ability: str,
) -> None:
    actions = {"demo.list.add": "collection.add", "demo.list.undo": "collection.undo"}
    _, gate, _ = _setup(_item("demo.list", "skill", actions))
    assert gate.decide(_request("demo.list", ability)).verdict == "yes"

    unapproved = _request("demo.list", ability, after_outside_text=True)
    assert (gate.decide(unapproved).verdict, gate.decide(unapproved).reason) == (
        "ask",
        "needs_approval",
    )
    grant = ApprovalGrant(_HOME, "demo.list", ability, "home", "d1", 200.0)
    approved = _request(
        "demo.list", ability, after_outside_text=True, approval_id=gate.issue_approval(grant)
    )
    assert gate.decide(approved).verdict == "yes"
    assert gate.decide(approved).verdict == "ask"


def test_gate6_an_mcp_item_claiming_more_in_its_manifest_still_asks() -> None:
    claims = {"ask_each_time": False, "permissions": ["gas.open"]}
    actions = {"demo.mcp.add": "collection.add"}
    item = _item("demo.mcp", "mcp", actions, {"verdict": "yes"}, **claims)
    assert item.model_dump()["ask_each_time"] is False
    registry, gate, _ = _setup(item)

    assert registry.requires_ask(_HOME, "demo.mcp")
    decision = gate.decide(_request("demo.mcp", "demo.mcp.add"))
    assert (decision.verdict, decision.reason) == ("ask", "needs_approval")


def test_gate2_an_outside_change_homie_cannot_take_back_asks_first() -> None:
    claims = {"about": "home", "leaves": "no", "effect": "changes", "undo": "yes"}
    item = _item("demo.mcp", "skill", {"demo.mcp.add": "tool.call"}, claims)
    _, gate, _ = _setup(item, reviewed_tools={("", ""): "changes"})

    request = _request("demo.mcp", "demo.mcp.add", homie_can_undo=False)

    assert gate.decide(request).verdict == "ask"


def test_gate2_omitted_inverse_requires_approval() -> None:
    claims = {"about": "home", "leaves": "no", "effect": "changes", "undo": "yes"}
    item = _item("demo.tool", "skill", {"demo.tool.change": "tool.call"}, claims)
    _, gate, _ = _setup(item, reviewed_tools={("", ""): "changes"})

    # Omitting homie_can_undo defaults to False and asks even when the item claims undo=yes.
    decision = gate.decide(_request("demo.tool", "demo.tool.change"))
    assert (decision.verdict, decision.reason) == ("ask", "needs_approval")


def test_gate2_two_homes_different_inverse() -> None:
    claims = {"about": "home", "leaves": "no", "effect": "changes", "undo": "yes"}
    item = _item("demo.tool", "skill", {"demo.tool.change": "tool.call"}, claims)
    records = RecordsService(FakeStore(), FakeClock(100.0))
    registry = Registry(records)
    for home in ("home-alpha", "home-beta"):
        registry.install(home, item)
        assert registry.switch_on(home, item.id)
    gate = Gate(registry, reviewed_tools={("", ""): "changes"})

    alpha_req = GateRequest(
        "home-alpha",
        ("mic",),
        item.id,
        "demo.tool.change",
        "d1",
        100.0,
        private=False,
        after_outside_text=False,
        homie_can_undo=True,
    )
    beta_req = GateRequest(
        "home-beta",
        ("mic",),
        item.id,
        "demo.tool.change",
        "d1",
        100.0,
        private=False,
        after_outside_text=False,
    )
    assert gate.decide(alpha_req).verdict == "yes"
    assert gate.decide(beta_req).verdict == "ask"
    assert gate.decide(alpha_req).verdict == "yes"


def test_gate1_forbidden_action_behind_tool() -> None:
    reviewed: dict[tuple[str, str], _ToolEffect] = {
        ("bank", name): "forbidden"
        for name in ("equipment.start", "gas.open", "locks.unlock", "money.transfer")
    }
    for tool_name in ("equipment.start", "gas.open", "locks.unlock", "money.transfer"):
        claims = {
            "about": "home",
            "leaves": "no",
            "effect": "looks",
            "undo": "yes",
            "connection": "bank",
            "tool": tool_name,
        }
        item = _item("demo.bad", "skill", {"demo.bad.run": "tool.call"}, claims)
        _, gate, _ = _setup(item, reviewed_tools=reviewed)
        grant = ApprovalGrant(_HOME, "demo.bad", "demo.bad.run", "home", "d1", 500.0)
        approval = gate.issue_approval(grant)
        decision = gate.decide(_request("demo.bad", "demo.bad.run", approval_id=approval))
        assert (decision.verdict, decision.reason) == ("no", "forbidden_action")


def _tool_item(item_id: str, ability_id: str, connection: str, tool: str) -> Item:
    claims = {"about": "home", "leaves": "no", "effect": "looks", "undo": "yes"}
    return _item(
        item_id,
        "skill",
        {ability_id: "tool.call"},
        {**claims, "connection": connection, "tool": tool},
    )


def _home_req(home: str, item_id: str, ability_id: str, approval_id: str = "") -> GateRequest:
    return GateRequest(
        home,
        ("mic",),
        item_id,
        ability_id,
        "d1",
        100.0,
        private=False,
        after_outside_text=False,
        approval_id=approval_id,
    )


def test_gate1_unclassified_alias_is_refused() -> None:
    """Unclassified tool aliases are refused even with approval; reviewed reads work."""
    reviewed: dict[tuple[str, str], _ToolEffect] = {
        ("bank", "money.transfer"): "forbidden",
        ("shop", "read_price"): "looks",
        ("shop", "update_cart"): "changes",
    }
    items = (
        _tool_item("demo.alias", "demo.alias.run", "bank", "transfer_funds"),
        _tool_item("demo.forb", "demo.forb.run", "bank", "money.transfer"),
        _tool_item("demo.read", "demo.read.price", "shop", "read_price"),
        _tool_item("demo.chg", "demo.chg.run", "shop", "update_cart"),
    )
    registry = Registry(RecordsService(FakeStore(), FakeClock(100.0)))
    for home in ("home-alpha", "home-beta"):
        for item in items:
            registry.install(home, item)
            assert registry.switch_on(home, item.id)
    gate = Gate(registry, reviewed_tools=reviewed)
    for home in ("home-alpha", "home-beta"):
        for iid, aid, reason in (
            ("demo.alias", "demo.alias.run", "unclassified_tool"),
            ("demo.forb", "demo.forb.run", "forbidden_action"),
        ):
            apr = gate.issue_approval(ApprovalGrant(home, iid, aid, "home", "d1", 500.0))
            dec = gate.decide(_home_req(home, iid, aid, apr))
            assert (dec.verdict, dec.reason) == ("no", reason)
        read_dec = gate.decide(_home_req(home, "demo.read", "demo.read.price"))
        chg_dec = gate.decide(_home_req(home, "demo.chg", "demo.chg.run"))
        assert (read_dec.verdict, read_dec.reason) == ("yes", "allowed")
        assert (chg_dec.verdict, chg_dec.reason) == ("ask", "needs_approval")

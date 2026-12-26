"""More tests for harness/gate: stored flags, private answers, approvals and item claims."""

from typing import Any

from contracts.generated.homie_item_1 import Item
from harness.gate.gate import Gate, GateRequest
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry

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


def _setup(*items: Item) -> tuple[Registry, Gate, RecordsService]:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    registry = Registry(records)
    for item in items:
        registry.install(_HOME, item)
        assert registry.switch_on(_HOME, item.id)
    return registry, Gate(registry), records


def _request(item_id: str, ability_id: str, **facts: Any) -> GateRequest:
    given: dict[str, Any] = {"private": False, "after_outside_text": False} | facts
    return GateRequest(_HOME, ("mic",), item_id, ability_id, "d1", 100.0, **given)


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

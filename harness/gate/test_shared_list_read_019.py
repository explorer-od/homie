"""Tests for 019 R7: reading the home's own shared list needs no yes after outside text."""

from dataclasses import replace

from contracts.generated.homie_item_1 import Item
from harness.gate.gate import Gate, GateRequest, compute_payload_digest
from harness.gate.wider import Answer, AskedFrom, PatchOwners
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry

_ABILITIES: list[dict[str, object]] = [
    {
        "id": "shopping.read",
        "action": "collection.list",
        "collection": "shopping",
        "about": "home",
        "effect": "looks",
        "leaves": "no",
    },
    {
        "id": "shopping.read.missing_col",
        "action": "collection.list",
        "collection": "undeclared",
        "about": "home",
        "effect": "looks",
        "leaves": "no",
    },
    {
        "id": "shopping.read.no_about",
        "action": "collection.list",
        "collection": "shopping",
        "effect": "looks",
        "leaves": "no",
    },
    {
        "id": "shopping.read.named_recv",
        "action": "collection.list",
        "collection": "shopping",
        "about": "home",
        "effect": "looks",
        "leaves": "no",
        "receiver": "Cloud",
    },
    {
        "id": "shopping.add",
        "action": "collection.add",
        "collection": "shopping",
        "about": "home",
        "effect": "changes",
        "leaves": "no",
    },
    {
        "id": "shopping.remove",
        "action": "collection.remove",
        "collection": "shopping",
        "about": "home",
        "effect": "changes",
        "leaves": "no",
    },
    {
        "id": "shopping.update",
        "action": "collection.update",
        "collection": "shopping",
        "about": "home",
        "effect": "changes",
        "leaves": "no",
    },
    {
        "id": "shopping.clear",
        "action": "collection.clear",
        "collection": "shopping",
        "about": "home",
        "effect": "changes",
        "leaves": "no",
    },
    {
        "id": "ext.look",
        "action": "tool.call",
        "connection": "shop",
        "tool": "read_price",
        "about": "home",
        "effect": "looks",
        "leaves": "yes",
        "undo": "yes",
        "receiver": "Shop",
    },
    {
        "id": "ext.send",
        "action": "tool.call",
        "connection": "shop",
        "tool": "send_list",
        "about": "home",
        "effect": "changes",
        "leaves": "yes",
        "undo": "no",
        "receiver": "Shop",
    },
]


def _setup() -> Gate:
    clock = FakeClock(1_700_000_000.0)
    registry = Registry(RecordsService(FakeStore(), clock))
    item = Item.model_validate(
        {
            "format": "homie.item/1",
            "id": "home.lists",
            "title": "Lists",
            "version": "1.0.0",
            "kind": "skill",
            "needs_parts": ["mic"],
            "collections": ["shopping"],
            "abilities": _ABILITIES,
        }
    )
    registry.install("home-1", item)
    registry.switch_on("home-1", item.id)
    return Gate(
        registry,
        reviewed_tools={("shop", "read_price"): "looks", ("shop", "send_list"): "changes"},
    )


def _req(ability_id: str) -> GateRequest:
    return GateRequest(
        home_id="home-1",
        patch_parts=("mic",),
        item_id="home.lists",
        ability_id=ability_id,
        payload_digest=compute_payload_digest("home.lists", ability_id),
        now_s=1_700_000_000.0,
        private=False,
        patch_shared=True,
        shared_this_answer=False,
        after_outside_text=True,
        receiver="home",
    )


def test_gate_019_shared_list_read_runs_after_outside_text_while_other_actions_keep_rules() -> None:
    """019 R7: Local shared list read needs no yes after outside text; others keep rules."""
    gate = _setup()
    ok = gate.decide(_req("shopping.read"))
    assert ok.verdict == "yes"
    assert ok.reason == "allowed"

    for aid in (
        "ext.look",
        "shopping.read.missing_col",
        "shopping.read.no_about",
        "shopping.read.named_recv",
        "shopping.add",
        "shopping.remove",
        "shopping.update",
        "shopping.clear",
        "ext.send",
    ):
        dec = gate.decide(_req(aid))
        assert dec.verdict == "ask", f"expected ask for {aid}, got {dec.verdict} ({dec.reason})"

    assert gate.decide(replace(_req("shopping.read"), receiver="Shop")).verdict == "ask"
    assert gate.decide(replace(_req("shopping.read"), private=None)).verdict == "no"
    priv_refused = gate.decide(replace(_req("shopping.read"), private=True))
    assert priv_refused.verdict == "no"
    assert priv_refused.reason == "private_to_phone"
    priv_shared = gate.decide(replace(_req("shopping.read"), private=True, shared_this_answer=True))
    assert priv_shared.verdict == "ask"

    owners = PatchOwners(personal=False, people=("asha",), admin="asha")
    req = replace(_req("ext.look"), after_outside_text=False, receiver="Shop")
    asked_from = AskedFrom(patch_id="p1", target_digest="td-1", owners=owners, grants=())
    grant = gate.widen(req, asked_from, Answer(person="asha", lasts="always", until=0))
    assert grant is not None
    covered = AskedFrom(patch_id="p1", target_digest="td-1", owners=owners, grants=(grant,))
    dec = gate.decide(req, covered)
    assert dec.verdict == "yes"
    assert dec.reason == "wider_yes"


def test_gate_019_shared_list_read_stays_isolated_across_two_homes() -> None:
    """Constitution rule 17: list enabled in home-1 only stays refused in home-2."""
    clock = FakeClock(1_700_000_000.0)
    registry = Registry(RecordsService(FakeStore(), clock))
    item = Item.model_validate(
        {
            "format": "homie.item/1",
            "id": "home.lists",
            "title": "Lists",
            "version": "1.0.0",
            "kind": "skill",
            "needs_parts": ["mic"],
            "collections": ["shopping"],
            "abilities": _ABILITIES,
        }
    )
    registry.install("home-1", item)
    registry.switch_on("home-1", item.id)
    registry.install("home-2", item)
    gate = Gate(
        registry,
        reviewed_tools={("shop", "read_price"): "looks", ("shop", "send_list"): "changes"},
    )
    assert gate.decide(_req("shopping.read")).verdict == "yes"
    h2_refused = gate.decide(replace(_req("shopping.read"), home_id="home-2"))
    assert h2_refused.verdict == "no"
    assert h2_refused.reason == "not_allowed"
    assert gate.decide(_req("shopping.read")).verdict == "yes"
    assert gate.decide(replace(_req("shopping.read"), home_id="home-2")).verdict == "no"

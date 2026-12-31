"""Wider yeses and the admin's choice for an outside tool (GATE-4, GATE-6, from 006 R3-R6, R11)."""

import hashlib
import json
from dataclasses import fields, replace

import pytest

from contracts.generated.homie_item_1 import Item
from harness.gate.gate import Gate, GateRequest, ToolEffect
from harness.gate.wider import Answer, AskedFrom, Length, PatchOwners
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry

HOME, OTHER = "home-alpha", "home-beta"
TOOL, PRICE, ADD = "demo.shop", "demo.shop.price", "demo.shop.add"
NOW = 1000
SHARED = PatchOwners(personal=False, people=("asha", "ravi"), admin="admin")
HERS = PatchOwners(personal=True, people=("asha",), admin="admin")


def _ability(ability_id: str, **changes: str) -> dict[str, str]:
    name = ability_id.rsplit(".", 1)[1]
    facts = {"about": "home", "effect": "looks", "leaves": "yes", "undo": "no"}
    facts["receiver"] = "demoshop"
    return {
        "id": ability_id,
        "action": "tool.call",
        "connection": "shop",
        "tool": name,
        **facts,
        **changes,
    }


def _item(version: str = "1.0.0", **add: str) -> Item:
    at_home = {"effect": "changes", "leaves": "no", "undo": "yes", "receiver": "", **add}
    return Item.model_validate(
        {
            "format": "homie.item/1",
            "id": TOOL,
            "kind": "mcp",
            "version": version,
            "title": "Shop",
            "abilities": [_ability(PRICE), _ability(ADD, **at_home)],
        }
    )


def _gate(item: Item | None = None) -> tuple[Gate, Registry]:
    registry = Registry(RecordsService(FakeStore(), FakeClock(float(NOW))))
    for home in (HOME, OTHER):
        registry.install(home, item or _item())
        registry.switch_on(home, TOOL)
    reviewed: dict[tuple[str, str], ToolEffect] = {
        ("shop", "price"): "looks",
        ("shop", "add"): "changes",
    }
    return Gate(registry, reviewed_tools=reviewed), registry


def _ask(ability_id: str = PRICE, /, **changes: object) -> tuple[GateRequest, AskedFrom]:
    leaving = ability_id == PRICE
    known = AskedFrom("patch-kitchen", "shop-endpoint" if leaving else "", SHARED)
    request = GateRequest(
        home_id=HOME,
        patch_parts=("mic",),
        item_id=TOOL,
        ability_id=ability_id,
        payload_digest="words-1",
        now_s=float(NOW),
        private=False,
        after_outside_text=False,
        receiver="demoshop" if leaving else "",
    )
    about_patch = {f.name for f in fields(AskedFrom)}
    return (
        replace(request, **{k: v for k, v in changes.items() if k not in about_patch}),
        replace(known, **{k: v for k, v in changes.items() if k in about_patch}),
    )


@pytest.mark.parametrize(
    ("person", "owners", "offered"),
    [
        ("admin", SHARED, ("once", "until", "always")),
        ("asha", SHARED, ("once",)),
        ("mina", SHARED, ()),
        ("", SHARED, ()),
        ("asha", HERS, ("once", "until", "always")),
        ("admin", HERS, ()),
        ("ravi", HERS, ()),
    ],
)
def test_gate6_who_may_answer_and_for_how_long(
    person: str, owners: PatchOwners, offered: tuple[Length, ...]
) -> None:
    gate, _ = _gate()
    assert gate.offers(person, *_ask(owners=owners)) == offered


@pytest.mark.parametrize(
    "changes",
    [{"after_outside_text": True}, {"private": True, "shared_this_answer": True}, {"owners": None}],
)
def test_gate6_some_requests_allow_no_wider_yes(changes: dict[str, object]) -> None:
    gate, _ = _gate()
    asked = _ask(**changes)
    assert "always" not in gate.offers("admin", *asked)
    assert gate.widen(*asked, Answer("admin", "always")) is None


def test_gate6_irreversible_outside_write_allows_no_wider_yes() -> None:
    """An irreversible outside change (such as add-to-cart) offers 'once' only (015 R6)."""
    gate, _ = _gate(_item(leaves="yes", undo="no", receiver="demoshop"))
    asked = _ask(ADD, receiver="demoshop", target_digest="ep-shop-1")
    assert gate.offers("admin", *asked) == ("once",)
    assert gate.widen(*asked, Answer("admin", "always")) is None


def test_gate4_a_wider_yes_answers_the_next_time_without_asking() -> None:
    gate, _ = _gate()
    grant = gate.widen(*_ask(), Answer("admin", "always", 0))
    assert grant is not None
    assert (grant.patch_id, grant.receiver, grant.granted_by) == (
        "patch-kitchen",
        "demoshop",
        "admin",
    )
    assert (grant.ends_at, grant.stopped, grant.granted_at) == (0, False, NOW)
    assert gate.decide(*_ask()).verdict == "ask"
    for words in ("words-1", "words-2"):
        decision = gate.decide(*_ask(payload_digest=words, grants=(grant,)))
        assert (decision.verdict, decision.reason) == ("yes", "wider_yes")


@pytest.mark.parametrize(
    "changes",
    [
        {"home_id": OTHER, "patch_id": "patch-theirs"},
        {"patch_id": "patch-bathroom"},
        {"patch_id": ""},
        {"ability_id": ADD},
        {"target_digest": "another-endpoint"},
        {"receiver": "othershop"},
        {"after_outside_text": True},
        {"private": True, "shared_this_answer": True},
        {"owners": None},
        {"owners": HERS},
    ],
)
def test_gate4_a_wider_yes_covers_nothing_else(changes: dict[str, object]) -> None:
    gate, _ = _gate()
    grant = gate.widen(*_ask(), Answer("admin", "always", 0))
    assert grant is not None
    assert gate.decide(*_ask(grants=(grant,), **changes)).verdict != "yes"


def test_gate4_a_changed_item_is_asked_about_again() -> None:
    gate, registry = _gate()
    grant = gate.widen(*_ask(), Answer("admin", "always", 0))
    assert grant is not None
    registry.install(HOME, _item("1.0.1"))
    registry.switch_on(HOME, TOOL)
    assert gate.decide(*_ask(grants=(grant,))).verdict == "ask"


def test_gate4_a_timed_yes_ends_and_a_stopped_one_is_over() -> None:
    gate, _ = _gate()
    grant = gate.widen(*_ask(), Answer("admin", "until", NOW + 60))
    assert grant is not None
    assert gate.decide(*_ask(grants=(grant,), now_s=NOW + 59.0)).verdict == "yes"
    assert gate.decide(*_ask(grants=(grant,), now_s=NOW + 60.0)).verdict == "ask"
    stopped = grant.model_copy(update={"stopped": True})
    assert gate.decide(*_ask(grants=(stopped,))).verdict == "ask"


def test_gate4_a_yes_from_somebody_who_may_no_longer_give_it_does_not_count() -> None:
    gate, _ = _gate()
    grant = gate.widen(*_ask(owners=HERS), Answer("asha", "always", 0))
    assert grant is not None
    assert gate.decide(*_ask(owners=HERS, grants=(grant,))).verdict == "yes"
    assert gate.decide(*_ask(owners=SHARED, grants=(grant,))).verdict == "ask"


@pytest.mark.parametrize(
    ("person", "lasts", "until", "changes"),
    [
        ("asha", "always", 0, {}),
        ("mina", "always", 0, {}),
        ("admin", "once", 0, {}),
        ("admin", "until", 0, {}),
        ("admin", "until", NOW, {}),
        ("admin", "until", 4102444801, {}),
        ("admin", "always", 0, {"target_digest": ""}),
        ("admin", "always", 0, {"patch_id": ""}),
        ("admin", "always", 0, {"item_id": "demo.none"}),
        ("admin", "always", 0, {"ability_id": "demo.shop.none"}),
    ],
)
def test_gate6_an_answer_that_may_not_widen_makes_no_grant(
    person: str, lasts: Length, until: int, changes: dict[str, object]
) -> None:
    gate, _ = _gate()
    assert gate.widen(*_ask(**changes), Answer(person, lasts, until)) is None


def test_gate6_an_ability_that_says_too_little_takes_no_wider_yes() -> None:
    gate, _ = _gate(_item(effect="unstated", leaves="unstated"))
    assert gate.offers("admin", *_ask(ADD)) == ("once",)


def test_gate6_the_admins_choice_lets_an_undoable_change_at_home_run() -> None:
    gate, registry = _gate()
    assert gate.decide(*_ask(ADD)).verdict == "ask"
    registry.set_unasked(HOME, TOOL, ADD, digest=registry.choice_digest(HOME, TOOL), unasked=True)
    assert gate.decide(*_ask(ADD)).verdict == "yes"
    assert gate.decide(*_ask(ADD, home_id=OTHER)).verdict == "ask"
    for changes in ({"after_outside_text": True}, {"private": True, "shared_this_answer": True}):
        assert gate.decide(*_ask(ADD, **changes)).verdict == "ask"


@pytest.mark.parametrize(
    "facts",
    [
        {"undo": "no"},
        {"leaves": "yes"},
        {"receiver": "demoshop"},
        {"about": "person"},
        {"leaves": "unstated"},
    ],
)
def test_gate6_the_choice_never_covers_what_leaves_or_cannot_be_undone(
    facts: dict[str, str],
) -> None:
    plain, chosen = _gate()
    chosen.set_unasked(HOME, TOOL, ADD, digest=chosen.choice_digest(HOME, TOOL), unasked=True)
    assert plain.decide(*_ask(ADD)).verdict == "yes"
    gate, registry = _gate(_item(**facts))
    registry.set_unasked(HOME, TOOL, ADD, digest=registry.choice_digest(HOME, TOOL), unasked=True)
    assert gate.decide(*_ask(ADD)).verdict == "ask"


def test_gate6_nothing_is_offered_for_a_tool_the_home_never_reviewed() -> None:
    _, registry = _gate()
    unreviewed = Gate(registry)
    assert unreviewed.offers("admin", *_ask()) == ()
    assert unreviewed.widen(*_ask(), Answer("admin", "always")) is None


def test_gate6_a_choice_taken_back_counts_from_the_next_question() -> None:
    gate, registry = _gate()
    shown = registry.choice_digest(HOME, TOOL)
    registry.set_unasked(HOME, TOOL, ADD, digest=shown, unasked=True)
    assert gate.decide(*_ask(ADD)).verdict == "yes"
    registry.set_unasked(HOME, TOOL, ADD, digest=shown, unasked=False)
    assert gate.decide(*_ask(ADD)).verdict == "ask"


def test_gate6_a_stored_item_with_two_abilities_of_one_id_is_offered_nothing() -> None:
    records = RecordsService(FakeStore(), FakeClock(float(NOW)))
    registry = Registry(records)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    gate = Gate(registry, reviewed_tools={("shop", "add"): "changes"})
    assert gate.offers("admin", *_ask(ADD)) != ()
    raw = records.get_kv(HOME, "registry", TOOL)
    assert raw
    payload = _item().model_dump()
    payload["abilities"] *= 2
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    saved = json.loads(raw) | {"item": payload, "digest": digest}
    records.put_kv(HOME, "registry", TOOL, json.dumps(saved))
    assert gate.offers("admin", *_ask(ADD)) == ()
    assert gate.widen(*_ask(ADD), Answer("admin", "always")) is None


def test_gate6_nobody_answers_on_a_personal_patch_that_belongs_to_nobody() -> None:
    """As after its person's last phone was removed, until the admin assigns it (R3)."""
    gate, _ = _gate()
    request, asked_from = _ask(ADD, patch_shared=False)
    unassigned = replace(asked_from, owners=PatchOwners(personal=True, people=(), admin="admin"))
    assert gate.offers("admin", request, replace(asked_from, owners=HERS)) == ()
    assert gate.offers("asha", request, replace(asked_from, owners=HERS)) != ()
    for person in ("admin", "asha", ""):
        assert gate.offers(person, request, unassigned) == ()
        assert gate.widen(request, unassigned, Answer(person, "always")) is None


def test_gate6_disabled_item_cannot_create_future_consent() -> None:
    """A disabled item offers no yes lengths and creates no grant, while another home still can."""
    gate, registry = _gate()
    registry.switch_off(HOME, TOOL)
    assert gate.decide(*_ask()).verdict == "no"
    assert gate.offers("admin", *_ask()) == ()
    assert gate.widen(*_ask(), Answer("admin", "always")) is None
    assert gate.offers("admin", *_ask(home_id=OTHER)) == ("once", "until", "always")

    registry.switch_on(HOME, TOOL)
    assert gate.decide(*_ask()).verdict == "ask"

"""An ability ID names one ability, so a choice can't mean two things (REG-3)."""

import hashlib
import json

import pytest

from contracts.generated.homie_item_1 import Item
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import AmbiguousItemError, Registry

HOME, OTHER = "home-alpha", "home-beta"
TOOL, ADD = "demo.shop", "demo.shop.add"


def _ability(ability_id: str) -> dict[str, object]:
    facts = {"effect": "changes", "leaves": "no", "undo": "yes", "about": "home"}
    return {"id": ability_id, "action": "tool.call", **facts}


def _item(version: str = "1.0.0") -> Item:
    return Item.model_validate(
        {
            "format": "homie.item/1",
            "id": TOOL,
            "kind": "mcp",
            "version": version,
            "title": "Shop",
            "needs_parts": ["mic"],
            "abilities": [_ability(ADD)],
        }
    )


def _shown(registry: Registry, home: str = HOME) -> str:
    """The digest of the version a set-up screen would show."""
    return registry.choice_digest(home, TOOL)


_BOTH_ORDERS = [("yes", "no"), ("no", "yes")]


def _twice_named(first: str, second: str, version: str = "1.0.0") -> Item:
    abilities = [_ability(ADD) | {"leaves": leaves} for leaves in (first, second)]
    return Item.model_validate(_item(version).model_dump() | {"abilities": abilities})


def _stored_before(records: RecordsService, item: Item, home: str = HOME) -> None:
    """Leave an item as an earlier version stored it, with a choice already saved."""
    registry = Registry(records)
    registry.install(home, _item())
    registry.switch_on(home, TOOL)
    raw = records.get_kv(home, "registry", TOOL)
    assert raw
    payload = item.model_dump()
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    choice = {"digest": digest, "abilities": [ADD]}
    saved = json.loads(raw) | {"item": payload, "digest": digest, "unasked": choice}
    records.put_kv(home, "registry", TOOL, json.dumps(saved))


@pytest.mark.parametrize(("first", "second"), _BOTH_ORDERS)
def test_reg3_an_item_with_two_abilities_of_one_id_is_not_installed(
    first: str, second: str
) -> None:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    registry = Registry(records)
    with pytest.raises(AmbiguousItemError):
        registry.install(HOME, _twice_named(first, second))
    assert registry.find(HOME, TOOL) is None
    # As an update it changes nothing: the old version and its choice stay.
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    registry.set_unasked(HOME, TOOL, ADD, digest=_shown(registry), unasked=True)
    with pytest.raises(AmbiguousItemError):
        registry.install(HOME, _twice_named(first, second, "1.0.1"))
    assert Registry(records).runs_unasked(HOME, TOOL, ADD)


@pytest.mark.parametrize(("first", "second"), _BOTH_ORDERS)
def test_reg3_a_choice_for_a_stored_ambiguous_item_is_neither_followed_nor_saved(
    first: str, second: str
) -> None:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    _stored_before(records, _twice_named(first, second))
    Registry(records).install(OTHER, _item())
    Registry(records).switch_on(OTHER, TOOL)
    restarted = Registry(records)
    assert not restarted.runs_unasked(HOME, TOOL, ADD)
    assert not restarted.set_unasked(HOME, TOOL, ADD, digest=_shown(restarted), unasked=True)
    # A home with a sound item of the same name is not affected.
    shown = _shown(restarted, OTHER)
    assert restarted.set_unasked(OTHER, TOOL, ADD, digest=shown, unasked=True)
    assert restarted.runs_unasked(OTHER, TOOL, ADD)

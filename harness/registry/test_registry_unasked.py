"""The admin's choice to let an outside tool's change run without asking (REG-3)."""

import pytest

from contracts.generated.homie_item_1 import Item
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore, PutIfRequest
from harness.records.service import RecordsService
from harness.registry.registry import Registry, RegistryBusyError

HOME, OTHER = "home-alpha", "home-beta"
TOOL, ADD, TICK = "demo.shop", "demo.shop.add", "demo.shop.tick"


def _ability(ability_id: str) -> dict[str, object]:
    return {
        "id": ability_id,
        "action": "tool.call",
        "about": "home",
        "effect": "changes",
        "leaves": "no",
        "undo": "yes",
    }


def _item(kind: str = "mcp", version: str = "1.0.0") -> Item:
    return Item.model_validate(
        {
            "format": "homie.item/1",
            "id": TOOL,
            "kind": kind,
            "version": version,
            "title": "Shop",
            "abilities": [_ability(ADD), _ability(TICK)],
        }
    )


def _installed(item: Item) -> Registry:
    registry = Registry(RecordsService(FakeStore(), FakeClock(100.0)))
    for home in (HOME, OTHER):
        registry.install(home, item)
        assert registry.switch_on(home, TOOL)
    return registry


def test_reg3_every_ability_is_asked_about_until_the_admin_chooses() -> None:
    registry = _installed(_item())
    assert not registry.runs_unasked(HOME, TOOL, ADD)
    assert registry.set_unasked(HOME, TOOL, ADD, unasked=True)
    assert registry.runs_unasked(HOME, TOOL, ADD)
    assert not registry.runs_unasked(HOME, TOOL, TICK)
    assert not registry.runs_unasked(OTHER, TOOL, ADD)


def test_reg3_the_choice_can_be_taken_back_one_ability_at_a_time() -> None:
    registry = _installed(_item())
    for ability in (ADD, TICK):
        assert registry.set_unasked(HOME, TOOL, ability, unasked=True)
    assert registry.set_unasked(HOME, TOOL, ADD, unasked=False)
    assert not registry.runs_unasked(HOME, TOOL, ADD)
    assert registry.runs_unasked(HOME, TOOL, TICK)


def test_reg3_the_choice_stays_when_the_same_item_is_installed_at_the_next_start() -> None:
    registry = _installed(_item())
    registry.set_unasked(HOME, TOOL, ADD, unasked=True)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    assert registry.runs_unasked(HOME, TOOL, ADD)


def test_reg3_a_changed_item_asks_again_even_when_changed_back() -> None:
    registry = _installed(_item())
    registry.set_unasked(HOME, TOOL, ADD, unasked=True)
    for version in ("1.0.1", "1.0.0"):
        registry.install(HOME, _item(version=version))
        registry.switch_on(HOME, TOOL)
        assert not registry.runs_unasked(HOME, TOOL, ADD)


def test_reg3_a_removed_item_asks_again_when_it_comes_back() -> None:
    registry = _installed(_item())
    registry.set_unasked(HOME, TOOL, ADD, unasked=True)
    assert registry.remove(HOME, TOOL)
    assert not registry.runs_unasked(HOME, TOOL, ADD)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    assert not registry.runs_unasked(HOME, TOOL, ADD)


def test_reg3_a_tool_that_is_switched_off_runs_nothing_unasked() -> None:
    registry = _installed(_item())
    registry.set_unasked(HOME, TOOL, ADD, unasked=True)
    registry.switch_off(HOME, TOOL)
    assert not registry.runs_unasked(HOME, TOOL, ADD)


@pytest.mark.parametrize(
    ("kind", "item_id", "ability"),
    [("mcp", "demo.none", ADD), ("mcp", TOOL, "demo.shop.none"), ("skill", TOOL, ADD)],
)
def test_reg3_only_a_change_of_an_installed_outside_tool_can_be_chosen(
    kind: str, item_id: str, ability: str
) -> None:
    registry = _installed(_item(kind))
    assert not registry.set_unasked(HOME, item_id, ability, unasked=True)
    assert not registry.runs_unasked(HOME, item_id, ability)


def test_reg3_no_choice_is_kept_for_an_item_whose_stored_bytes_were_changed() -> None:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    registry = Registry(records)
    registry.install(HOME, _item())
    raw = records.get_kv(HOME, "registry", TOOL)
    assert raw
    records.put_kv(HOME, "registry", TOOL, raw.replace('"Shop"', '"Other shop"'))
    assert not registry.set_unasked(HOME, TOOL, ADD, unasked=True)
    assert not registry.runs_unasked(HOME, TOOL, ADD)


class _AlwaysBeaten(FakeStore):
    """A store where somebody else always writes the choice first."""

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        if request.namespace == "registry_unasked":
            return False
        return super().put_kv_if(home_id, request, deadline_s=deadline_s)


def test_reg3_a_choice_that_cannot_be_saved_is_reported_and_not_made() -> None:
    registry = Registry(RecordsService(_AlwaysBeaten(), FakeClock(100.0)))
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    with pytest.raises(RegistryBusyError):
        registry.set_unasked(HOME, TOOL, ADD, unasked=True)
    assert not registry.runs_unasked(HOME, TOOL, ADD)


def test_reg3_a_choice_made_for_other_bytes_does_not_count() -> None:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    registry = Registry(records)
    registry.install(HOME, _item())
    registry.switch_on(HOME, TOOL)
    records.put_kv(HOME, "registry_unasked", TOOL, f'{{"digest": "old", "abilities": ["{ADD}"]}}')
    assert not registry.runs_unasked(HOME, TOOL, ADD)

"""Tests for harness/registry when a stored record is changed behind its back (REG-2, REG-3)."""

from collections.abc import Callable

import pytest

from contracts.generated.homie_item_1 import Item
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry

_HOME = "home-alpha"


def _item(item_id: str, kind: str = "skill") -> Item:
    return Item.model_validate(
        {
            "format": "homie.item/1",
            "id": item_id,
            "kind": kind,
            "version": "1.0.0",
            "title": "Demo Tool",
            "needs_parts": ["mic"],
        }
    )


def _installed_on(records: RecordsService, *items: Item) -> None:
    registry = Registry(records)
    for item in items:
        registry.install(_HOME, item)
        assert registry.switch_on(_HOME, item.id)


def _changed_record(records: RecordsService, item_id: str, old: str, new: str) -> str:
    """Change the stored record of the item and return what it held before."""
    raw = records.get_kv(_HOME, "registry", item_id)
    assert raw is not None
    assert old in raw
    records.put_kv(_HOME, "registry", item_id, raw.replace(old, new))
    return raw


_CHECKS: dict[str, Callable[[Registry], bool]] = {
    "offered_on": lambda r: [i.id for i in r.offered_on(_HOME, ("mic",))] == ["kept.skill"],
    "is_enabled": lambda r: not r.is_enabled(_HOME, "changed.skill"),
}


@pytest.mark.parametrize("check", sorted(_CHECKS))
def test_reg2_one_changed_byte_switches_off_without_find_first(check: str) -> None:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    _installed_on(records, _item("kept.skill"), _item("changed.skill"))
    original = _changed_record(records, "changed.skill", '"Demo Tool"', '"Demo TooL"')

    assert _CHECKS[check](Registry(records))

    # It was switched off, not only hidden: putting the bytes back does not switch it on.
    records.put_kv(_HOME, "registry", "changed.skill", original)
    assert not Registry(records).is_enabled(_HOME, "changed.skill")
    assert Registry(records).is_enabled(_HOME, "kept.skill")


def test_reg3_mcp_still_asks_each_time_after_its_stored_flag_is_turned_off() -> None:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    _installed_on(records, _item("demo.mcp", "mcp"))
    _changed_record(records, "demo.mcp", '"ask_each_time": true', '"ask_each_time": false')

    restarted = Registry(records)
    assert restarted.is_enabled(_HOME, "demo.mcp")
    assert restarted.requires_ask(_HOME, "demo.mcp")

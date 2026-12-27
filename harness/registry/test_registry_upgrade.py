"""Additive homie.item/1 optional fields preserve existing installs (CON-12, REG-2)."""

import hashlib
import json
from typing import Any

from contracts.generated.homie_item_1 import Item
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry

INDEX = ("registry_index", "items")
RECORDS = "registry"


def _legacy_item_dict(item_id: str, title: str) -> dict[str, Any]:
    """An installed homie.item/1 record saved before 005 added optional ability fields."""
    return {
        "format": "homie.item/1",
        "id": item_id,
        "kind": "skill",
        "version": "1.0.0",
        "title": title,
        "needs_parts": ["mic"],
        "collections": ["shopping"],
        "abilities": [
            {
                "id": f"{item_id}.add",
                "action": "collection.add",
                "collection": "shopping",
                "dedupe": True,
                "phrases": [],
            }
        ],
    }


def _legacy_digest(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _seed_legacy(
    records: RecordsService, home_id: str, item_dict: dict[str, Any], *, enabled: bool
) -> str:
    digest = _legacy_digest(item_dict)
    stored = {"item": item_dict, "digest": digest, "enabled": enabled, "ask_each_time": False}
    records.put_kv(home_id, RECORDS, str(item_dict["id"]), json.dumps(stored))
    records.put_kv(home_id, *INDEX, json.dumps([item_dict["id"]]))
    return digest


def test_reg2_upgrade_existing_enabled_item() -> None:
    store = FakeStore()
    records = RecordsService(store, FakeClock(100.0))
    legacy_a = _legacy_item_dict("demo.lists", "Lists A")
    legacy_b = _legacy_item_dict("demo.lists", "Lists B")
    old_digest_a = _seed_legacy(records, "home-a", legacy_a, enabled=True)
    _seed_legacy(records, "home-b", legacy_b, enabled=False)

    # First read upgrades intact pre-005 records in place without losing enabled/disabled state.
    reg = Registry(records)
    found_a = reg.find("home-a", "demo.lists")
    found_b = reg.find("home-b", "demo.lists")
    assert found_a is not None
    assert found_b is not None
    assert found_a.title == "Lists A"
    assert found_b.title == "Lists B"
    assert reg.is_enabled("home-a", "demo.lists") is True
    assert reg.is_enabled("home-b", "demo.lists") is False
    assert reg.digest("home-a", "demo.lists") != old_digest_a
    assert reg.verify_integrity("home-a", Item.model_validate(legacy_a)) is True

    # Restarting a fresh Registry on the same store keeps both homes intact and migrated.
    restarted = Registry(RecordsService(store, FakeClock(120.0)))
    assert restarted.is_enabled("home-a", "demo.lists") is True
    assert restarted.is_enabled("home-b", "demo.lists") is False
    assert [i.id for i in restarted.offered_on("home-a", ("mic",))] == ["demo.lists"]
    assert restarted.offered_on("home-b", ("mic",)) == []

    # Tampering with a pre-005 record is still refused and switched off (REG-2).
    tampered = _legacy_item_dict("demo.bad", "Bad")
    stored_bad = {
        "item": {**tampered, "title": "Altered"},
        "digest": _legacy_digest(tampered),
        "enabled": True,
        "ask_each_time": False,
    }
    records.put_kv("home-a", RECORDS, "demo.bad", json.dumps(stored_bad))
    records.put_kv("home-a", *INDEX, json.dumps(["demo.lists", "demo.bad"]))
    assert restarted.find("home-a", "demo.bad") is None
    assert restarted.is_enabled("home-a", "demo.bad") is False
    assert restarted.digest("home-a", "demo.bad") == ""

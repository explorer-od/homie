"""An ability ID names one ability for the gate as for the registry (GATE-2, REG-3)."""

import hashlib
import json

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.gate import Gate, GateRequest
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry


def test_gate2_a_stored_item_with_two_abilities_of_one_id_resolves_neither() -> None:
    """The gate and the registry must never each pick a different one."""
    records = RecordsService(FakeStore(), FakeClock(100.0))
    registry = Registry(records)
    sound = Item(
        format="homie.item/1",
        id="demo.lists",
        kind="skill",
        version="1.0.0",
        title="demo.lists",
        needs_parts=["mic"],
        abilities=[ItemAbilitiesItem(id="demo.lists.act", action="collection.add")],
    )
    registry.install("h1", sound)
    registry.switch_on("h1", sound.id)
    ask = GateRequest(
        home_id="h1",
        item_id=sound.id,
        ability_id="demo.lists.act",
        payload_digest="d",
        now_s=100.0,
        patch_parts=("mic",),
        patch_shared=True,
        private=False,
        shared_this_answer=False,
        after_outside_text=False,
    )
    assert Gate(registry).decide(ask).verdict == "yes"
    raw = records.get_kv("h1", "registry", sound.id)
    assert raw
    payload = sound.model_dump()
    payload["abilities"] *= 2
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    saved = json.loads(raw) | {"item": payload, "digest": digest}
    records.put_kv("h1", "registry", sound.id, json.dumps(saved))
    decision = Gate(registry).decide(ask)
    assert (decision.verdict, decision.reason) == ("no", "unknown_ability")

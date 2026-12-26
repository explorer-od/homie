"""Tests for the registry's one index of a home's items (REG-1, REG-4).

A change reads the index, merges itself in and writes it only over what it read, trying
again when another registry wrote first. Items listed by either earlier version, a plain
index or one entry per install in a reserved collection, stay installed; the reserved
collection is read only where the log shows that version wrote it, and never written.
"""

import hashlib
import json
import uuid
from typing import Literal

import pytest

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageError, StorageFullError
from harness.ports.storage import FakeStore, PutIfRequest, StoredEntry, UndoOutcome, WriteOutcome
from harness.records.service import RecordsService
from harness.registry.registry import Registry, RegistryBusyError

_ALPHA, _BETA, _GAMMA = "home-alpha", "home-beta", "home-gamma"
# The collection the previous version listed installs in, one entry each.
# A change gives up after this many lost writes (another registry wrote first each time).
_MOST_TRIES = 20
_OLD_MEMBERS = "registry/installed-items: a name longer than the 64 characters any item may give"


def _item(
    item_id: str,
    *,
    kind: Literal["skill", "guide", "mcp", "pack", "part"] = "skill",
    title: str = "Demo Tool",
) -> Item:
    return Item(
        format="homie.item/1",
        id=item_id,
        kind=kind,
        version="1.0.0",
        title=title,
        needs_parts=["mic"],
    )


class _Spy(RecordsService):
    """Records service that notes each collection call with its home."""

    def __init__(self, store: FakeStore) -> None:
        super().__init__(store, FakeClock(100.0))
        self.calls: list[tuple[str, str]] = []

    def add(
        self, home_id: str, collection: str, value: str, *, dedupe: bool, receipt_id: str
    ) -> WriteOutcome:
        self.calls.append(("add", home_id))
        return super().add(home_id, collection, value, dedupe=dedupe, receipt_id=receipt_id)

    def read(self, home_id: str, collection: str) -> list[StoredEntry]:
        self.calls.append(("read", home_id))
        return super().read(home_id, collection)

    def edit(self, home_id: str, collection: str, entry_id: str, new_value: str) -> bool:
        self.calls.append(("edit", home_id))
        return super().edit(home_id, collection, entry_id, new_value)

    def undo(self, home_id: str, receipt_id: str, *, collection: str = "") -> UndoOutcome:
        self.calls.append(("undo", home_id))
        return super().undo(home_id, receipt_id, collection=collection)


class _Store(FakeStore):
    """FakeStore whose conditional writes can fail as full, or always lose to another writer."""

    def __init__(self) -> None:
        super().__init__()
        self.index_full = False
        self.outraced = False
        self.tries = 0

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        self.tries += 1
        if self.index_full:
            raise StorageFullError("storage is full")
        return not self.outraced and super().put_kv_if(home_id, request, deadline_s=deadline_s)


def _record(item: Item, install_id: str | None) -> str:
    canonical = json.dumps(item.model_dump(), sort_keys=True, separators=(",", ":"))
    record: dict[str, object] = {
        "item": item.model_dump(),
        "digest": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
        "enabled": False,
        "ask_each_time": item.kind == "mcp",
    }
    if install_id is not None:
        record["install_id"] = install_id
    return json.dumps(record)


def _write_collection_way(
    records: RecordsService, home_id: str, items: list[tuple[Item, str]]
) -> None:
    """Store items as the collection version did; state is "on", "off" or "removed"."""
    for item, state in items:
        install_id = uuid.uuid4().hex
        records.put_kv(home_id, "registry", item.id, _record(item, install_id))
        receipt = f"registry:{item.id}:0"
        made = records.add(home_id, _OLD_MEMBERS, item.id, dedupe=False, receipt_id=receipt)
        if state == "on":
            switch = json.dumps({"install_id": install_id, "on": True})
            records.put_kv(home_id, "registry_switch", item.id, switch)
        if state == "removed":
            records.edit(home_id, _OLD_MEMBERS, made.entry_id, f"removed:{item.id}")


def _seen(registry: Registry, home_id: str, item_ids: list[str]) -> list[tuple[str, bool, bool]]:
    found = [(i, registry.find(home_id, i) is not None) for i in item_ids]
    return [(i, there, registry.is_enabled(home_id, i)) for i, there in found]


def test_reg1_reg4_no_registry_call_touches_a_records_collection() -> None:
    records = _Spy(FakeStore())
    registry = Registry(records)
    for home_id in (_ALPHA, _BETA):
        assert registry.find(home_id, "demo.skill") is None
        assert registry.offered_on(home_id, ("mic",)) == []
    registry.install(_ALPHA, _item("demo.skill"))
    registry.install(_BETA, _item("demo.mcp", kind="mcp"))
    assert registry.switch_on(_ALPHA, "demo.skill")
    assert registry.verify_integrity(_ALPHA, _item("demo.skill"))
    registry.install(_ALPHA, _item("demo.skill", title="Changed"))
    assert not registry.is_enabled(_ALPHA, "demo.skill")
    assert registry.switch_on(_ALPHA, "demo.skill")
    assert [i.id for i in registry.offered_on(_ALPHA, ("mic",))] == ["demo.skill"]
    assert registry.requires_ask(_BETA, "demo.mcp")
    assert registry.digest(_BETA, "demo.mcp")
    assert registry.switch_off(_BETA, "demo.mcp")
    assert registry.remove(_ALPHA, "demo.skill")
    assert not registry.remove(_ALPHA, "demo.skill")
    assert registry.find(_BETA, "demo.mcp") is not None
    assert records.calls == []
    assert records.audit_events(_ALPHA) == records.audit_events(_BETA) == []


def _collection_version_homes(store: FakeStore) -> None:
    plain = RecordsService(store, FakeClock(50.0))
    on, off, gone = _item("on.skill"), _item("off.mcp", kind="mcp"), _item("gone.skill")
    _write_collection_way(plain, _ALPHA, [(on, "on"), (off, "off"), (gone, "removed")])
    _write_collection_way(plain, _BETA, [(_item("beta.skill"), "on")])
    # A home of the first version, one plain index, that the collection version stopped in
    # after giving a.skill its entry and before deleting the index.
    for item_id in ("a.skill", "b.skill"):
        plain.put_kv(_GAMMA, "registry", item_id, _record(_item(item_id), None))
    plain.put_kv(_GAMMA, "registry_index", "items", json.dumps(["a.skill", "b.skill"]))
    plain.add(_GAMMA, _OLD_MEMBERS, "a.skill", dedupe=False, receipt_id="registry:a.skill:0")


_ALPHA_IDS = ["on.skill", "off.mcp", "gone.skill", "new.skill"]
_ALPHA_BEFORE = [
    ("on.skill", True, True),
    ("off.mcp", True, False),
    ("gone.skill", False, False),
    ("new.skill", False, False),
]


def test_reg4_items_the_collection_version_listed_stay_and_move_into_the_index() -> None:
    store = _Store()
    _collection_version_homes(store)
    records = _Spy(store)
    registry = Registry(records)
    assert _seen(registry, _ALPHA, _ALPHA_IDS) == _ALPHA_BEFORE
    assert registry.requires_ask(_ALPHA, "off.mcp")
    assert _seen(registry, _BETA, ["beta.skill"]) == [("beta.skill", True, True)]
    # A first change whose index write fails leaves the earlier listing as it was.
    store.index_full = True
    with pytest.raises(StorageFullError):
        registry.install(_ALPHA, _item("new.skill"))
    store.index_full = False
    assert _seen(Registry(records), _ALPHA, _ALPHA_IDS) == _ALPHA_BEFORE
    registry.install(_ALPHA, _item("new.skill"))
    assert registry.remove(_BETA, "beta.skill")
    records.calls.clear()
    after = [*_ALPHA_BEFORE[:3], ("new.skill", True, False)]
    assert _seen(Registry(records), _ALPHA, _ALPHA_IDS) == after
    assert _seen(Registry(records), _BETA, ["beta.skill"]) == [("beta.skill", False, False)]
    assert not registry.remove(_BETA, "beta.skill")
    assert records.calls == []
    # The earlier entries are left as they were: the index alone says what is installed.
    assert [e.value for e in RecordsService(store, FakeClock(1.0)).read(_BETA, _OLD_MEMBERS)] == [
        "beta.skill"
    ]


def test_reg4_a_home_stopped_mid_carry_over_keeps_every_item_of_its_plain_index() -> None:
    store = _Store()
    _collection_version_homes(store)
    records = _Spy(store)
    registry = Registry(records)
    ids = ["a.skill", "b.skill", "c.skill"]
    assert _seen(registry, _GAMMA, ids) == [(i, i != "c.skill", False) for i in ids]
    assert registry.remove(_GAMMA, "a.skill")
    registry.install(_GAMMA, _item("c.skill"))
    assert registry.switch_on(_GAMMA, "b.skill")
    assert _seen(Registry(records), _GAMMA, ids) == [
        ("a.skill", False, False),
        ("b.skill", True, True),
        ("c.skill", True, False),
    ]
    assert records.calls == []
    # No item may name the collection the earlier entries are read from.
    with pytest.raises(ValueError, match="collection"):
        ItemAbilitiesItem(id="add", action="collection.add", collection=_OLD_MEMBERS)
    with pytest.raises(ValueError, match="collection"):
        Item.model_validate({**_item("sneaky.skill").model_dump(), "collections": [_OLD_MEMBERS]})


def test_reg1_reg4_a_registry_always_outraced_stops_with_a_named_error_and_changes_nothing() -> (
    None
):
    store = _Store()
    registry = Registry(RecordsService(store, FakeClock(100.0)))
    registry.install(_ALPHA, _item("kept.skill"))
    store.outraced, store.tries = True, 0
    with pytest.raises(RegistryBusyError):
        registry.install(_ALPHA, _item("new.skill"))
    assert 1 < store.tries <= _MOST_TRIES
    with pytest.raises(RegistryBusyError):
        registry.remove(_ALPHA, "kept.skill")
    assert issubclass(RegistryBusyError, StorageError)
    store.outraced = False
    restarted = Registry(RecordsService(store, FakeClock(100.0)))
    assert _seen(restarted, _ALPHA, ["kept.skill", "new.skill"]) == [
        ("kept.skill", True, False),
        ("new.skill", False, False),
    ]
    assert restarted.switch_on(_ALPHA, "kept.skill")

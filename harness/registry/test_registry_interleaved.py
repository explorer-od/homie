"""Tests for harness/registry when another owner process changes the same store (REG-1, REG-4).

Another process shares the store but none of this process's locks, so one test takes those
locks away and let a second registry act while the first is mid-change.
"""

import contextlib
import hashlib
import json
from collections.abc import Callable
from typing import Literal

import pytest

from contracts.generated.homie_item_1 import Item
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageFullError
from harness.ports.storage import (
    AppendRequest,
    EditRequest,
    FakeStore,
    PutIfRequest,
    StoredEntry,
    UndoOutcome,
    WriteOutcome,
)
from harness.records.service import RecordsService
from harness.registry import registry as registry_module
from harness.registry.registry import Registry

_ALPHA = "home-alpha"
_BETA = "home-beta"
_IDS = ("legacy-on.skill", "legacy-off.mcp", "beta-only.skill", "new.skill", "other.skill")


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


def _write_old_way(records: RecordsService, home_id: str, items: list[tuple[Item, bool]]) -> None:
    """Store items as the previous version did: one record each and one index listing them."""
    for item, enabled in items:
        canonical = json.dumps(item.model_dump(), sort_keys=True, separators=(",", ":"))
        record = {
            "item": item.model_dump(),
            "digest": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
            "enabled": enabled,
            "ask_each_time": item.kind == "mcp",
        }
        records.put_kv(home_id, "registry", item.id, json.dumps(record))
    index = sorted(item.id for item, _ in items)
    records.put_kv(home_id, "registry_index", "items", json.dumps(index))


class _InterleavedStore(FakeStore):
    """FakeStore that lets another process act just before the first write of a change,
    and can fail the Nth write of any kind (counted only for the change itself)."""

    def __init__(self) -> None:
        super().__init__()
        self.before_first_write: Callable[[], object] | None = None
        self.fail_at: int | None = None
        self.writes = 0
        self._other = False

    def _tick(self) -> None:
        if self._other:
            return
        hook, self.before_first_write = self.before_first_write, None
        if hook is not None:
            self._other = True
            try:
                hook()
            finally:
                self._other = False
        self.writes += 1
        if self.writes == self.fail_at:
            raise StorageFullError("storage is full")

    def put_kv(
        self, home_id: str, namespace: str, key: str, value: str, *, deadline_s: float
    ) -> None:
        self._tick()
        super().put_kv(home_id, namespace, key, value, deadline_s=deadline_s)

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        self._tick()
        return super().put_kv_if(home_id, request, deadline_s=deadline_s)

    def delete_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> bool:
        self._tick()
        return super().delete_kv(home_id, namespace, key, deadline_s=deadline_s)

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        self._tick()
        return super().append_entry(home_id, request, deadline_s=deadline_s)

    def edit_entry(self, home_id: str, request: EditRequest, *, deadline_s: float) -> bool:
        self._tick()
        return super().edit_entry(home_id, request, deadline_s=deadline_s)


def _prepared() -> tuple[Registry, RecordsService, _InterleavedStore]:
    store = _InterleavedStore()
    records = RecordsService(store, FakeClock(100.0))
    on, off = _item("legacy-on.skill"), _item("legacy-off.mcp", kind="mcp")
    _write_old_way(records, _ALPHA, [(on, True), (off, False)])
    beta_on = _item("legacy-on.skill", title="Beta Tool")
    _write_old_way(records, _BETA, [(beta_on, False), (_item("beta-only.skill"), True)])
    store.writes = 0
    return Registry(records), records, store


def _observed(registry: Registry) -> list[object]:
    seen: list[object] = []
    for home_id in (_ALPHA, _BETA):
        for item_id in _IDS:
            found = registry.find(home_id, item_id)
            title = None if found is None else found.title
            enabled = registry.is_enabled(home_id, item_id)
            seen.append((home_id, item_id, title, enabled, registry.requires_ask(home_id, item_id)))
        seen.append([i.id for i in registry.offered_on(home_id, ("mic",))])
    return seen


_Change = Callable[[Registry], object]
_CASES: dict[str, tuple[_Change, _Change]] = {
    "install new, another installs": (
        lambda r: r.install(_ALPHA, _item("new.skill")),
        lambda r: r.install(_ALPHA, _item("other.skill")),
    ),
    "install again, another installs": (
        lambda r: r.install(_ALPHA, _item("legacy-on.skill", title="Changed")),
        lambda r: r.install(_ALPHA, _item("other.skill")),
    ),
    "remove, another installs": (
        lambda r: r.remove(_ALPHA, "legacy-on.skill"),
        lambda r: r.install(_ALPHA, _item("other.skill")),
    ),
    "remove, another removes another": (
        lambda r: r.remove(_ALPHA, "legacy-on.skill"),
        lambda r: r.remove(_ALPHA, "legacy-off.mcp"),
    ),
    "switch on, another installs it changed": (
        lambda r: r.switch_on(_ALPHA, "legacy-off.mcp"),
        lambda r: r.install(_ALPHA, _item("legacy-off.mcp", kind="mcp", title="Changed")),
    ),
    "switch off, another installs it changed": (
        lambda r: r.switch_off(_ALPHA, "legacy-on.skill"),
        lambda r: r.install(_ALPHA, _item("legacy-on.skill", title="Changed")),
    ),
}


def _serial(*changes: _Change) -> list[object]:
    registry, records, _ = _prepared()
    for change in changes:
        change(registry)
    assert _observed(Registry(records)) == _observed(registry)
    return _observed(registry)


def _interleaved(change: _Change, other: _Change, fail_at: int | None) -> tuple[int, list[object]]:
    registry, records, store = _prepared()
    store.before_first_write = lambda: other(Registry(records))
    store.fail_at = fail_at
    if fail_at is None:
        change(registry)
    else:
        with pytest.raises(StorageFullError):
            change(registry)
    store.fail_at = None
    assert store.before_first_write is None
    now = _observed(registry)
    assert _observed(Registry(records)) == now
    return store.writes, now


def test_reg1_reg4_change_from_another_process_mid_change_survives_success_or_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(registry_module, "_CHANGES", contextlib.nullcontext(), raising=False)
    for name, (change, other) in _CASES.items():
        writes, both = _interleaved(change, other, None)
        assert (name, both) == (name, _serial(change, other))
        only_other = _serial(other)
        for fail_at in range(1, writes + 1):
            _, after = _interleaved(change, other, fail_at)
            assert (name, fail_at, after) == (name, fail_at, only_other)


class _CountingRecords(RecordsService):
    """Records service that notes every collection call: the only way an item reaches records."""

    def __init__(self, store: FakeStore, clock: FakeClock) -> None:
        super().__init__(store, clock)
        self.collection_calls: list[str] = []

    def add(
        self, home_id: str, collection: str, value: str, *, dedupe: bool, receipt_id: str
    ) -> WriteOutcome:
        self.collection_calls.append("add")
        return super().add(home_id, collection, value, dedupe=dedupe, receipt_id=receipt_id)

    def read(self, home_id: str, collection: str) -> list[StoredEntry]:
        self.collection_calls.append("read")
        return super().read(home_id, collection)

    def edit(self, home_id: str, collection: str, entry_id: str, new_value: str) -> bool:
        self.collection_calls.append("edit")
        return super().edit(home_id, collection, entry_id, new_value)

    def undo(self, home_id: str, receipt_id: str, *, collection: str = "") -> UndoOutcome:
        self.collection_calls.append("undo")
        return super().undo(home_id, receipt_id, collection=collection)


def test_reg1_membership_is_kept_where_no_item_may_write() -> None:
    records = _CountingRecords(FakeStore(), FakeClock(100.0))
    registry = Registry(records)
    registry.install(_ALPHA, _item("demo.skill"))
    assert registry.remove(_ALPHA, "demo.skill")
    registry.install(_ALPHA, _item("demo.skill"))
    # An item reaches records only through a collection. Membership is kept in none, so no
    # item can list, hide or count another, and no log line names one.
    assert records.collection_calls == []
    assert records.audit_events(_ALPHA) == []
    assert registry.find(_ALPHA, "demo.skill") is not None
    assert not registry.is_enabled(_ALPHA, "demo.skill")

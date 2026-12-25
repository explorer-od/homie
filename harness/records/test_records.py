"""Tests for harness/records (REC-1 through REC-6)."""

import pytest

from harness.ports.clock import FakeClock
from harness.ports.errors import StorageError, StorageFullError
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService

PRIVATE_MARKER = "MARKER_WORD_9981"
TEN_MIN_PLUS = 601.0


def test_rec1_homes_are_strictly_isolated() -> None:
    store, clock = FakeStore(), FakeClock(100.0)
    records = RecordsService(store, clock)
    records.add("home-alpha", "c1", "item-a", dedupe=True, receipt_id="r-a")
    records.add("home-beta", "c1", "item-b", dedupe=True, receipt_id="r-b")
    records.put_kv("home-alpha", "cfg", "lang", "mr")
    records.put_kv("home-beta", "cfg", "lang", "hi")
    assert [e.value for e in records.read("home-alpha", "c1")] == ["item-a"]
    assert [e.value for e in records.read("home-beta", "c1")] == ["item-b"]
    assert records.get_kv("home-alpha", "cfg", "lang") == "mr"
    assert records.get_kv("home-beta", "cfg", "lang") == "hi"
    assert records.delete_kv("home-alpha", "cfg", "lang")
    assert records.get_kv("home-beta", "cfg", "lang") == "hi"


def test_rec2_change_is_saved_whole_or_not_at_all() -> None:
    store, clock = FakeStore(), FakeClock(100.0)
    records = RecordsService(store, clock)
    store.fail_full = True
    with pytest.raises(StorageFullError):
        records.add("home-alpha", "c1", "item-a", dedupe=False, receipt_id="r-1")
    store.fail_full = False
    assert records.read("home-alpha", "c1") == []
    assert records.audit_events("home-alpha") == []


def test_rec3_undo_restores_unchanged_and_refuses_edited_or_expired() -> None:
    store, clock = FakeStore(), FakeClock(200.0)
    records = RecordsService(store, clock)
    first = records.add("home-alpha", "c1", "one", dedupe=False, receipt_id="r-1")
    second = records.add("home-alpha", "c1", "two", dedupe=False, receipt_id="r-2")
    third = records.add("home-alpha", "c1", "three", dedupe=False, receipt_id="r-3")
    assert first.added
    assert second.added
    assert third.added

    assert records.undo("home-alpha", "r-1").undone
    assert [e.value for e in records.read("home-alpha", "c1")] == ["two", "three"]

    clock.advance(10.0)
    assert records.edit("home-alpha", "c1", second.entry_id, "two-edited")
    edited_undo = records.undo("home-alpha", "r-2")
    assert not edited_undo.undone
    assert edited_undo.reason == "changed"

    clock.advance(TEN_MIN_PLUS)
    expired_undo = records.undo("home-alpha", "r-3")
    assert not expired_undo.undone
    assert expired_undo.reason == "expired"


def test_rec4_erased_data_does_not_return_from_backup() -> None:
    store, clock = FakeStore(), FakeClock(300.0)
    records = RecordsService(store, clock)
    records.add("home-alpha", "c1", "keep-until-erase", dedupe=False, receipt_id="r-1")
    records.add("home-beta", "c1", "stays", dedupe=False, receipt_id="r-2")
    records.erase_home("home-alpha")
    assert records.is_erased("home-alpha")
    assert not records.is_erased("home-beta")
    with pytest.raises(StorageError):
        records.read("home-alpha", "c1")
    assert [e.value for e in records.read("home-beta", "c1")] == ["stays"]


def test_rec5_logs_contain_no_private_words() -> None:
    store, clock = FakeStore(), FakeClock(400.0)
    records = RecordsService(store, clock)
    added = records.add("home-alpha", "c1", PRIVATE_MARKER, dedupe=False, receipt_id="r-1")
    records.edit("home-alpha", "c1", added.entry_id, f"{PRIVATE_MARKER}_2")
    records.undo("home-alpha", "r-1")
    events = records.audit_events("home-alpha")
    assert events
    for event in events:
        assert PRIVATE_MARKER not in event.detail
        assert PRIVATE_MARKER not in event.event_type


def test_rec6_another_homes_key_opens_nothing() -> None:
    store, clock = FakeStore(), FakeClock(500.0)
    records = RecordsService(store, clock)
    records.add("home-alpha", "c1", "alpha-only", dedupe=False, receipt_id="r-1")
    assert records.read("home-beta", "c1") == []
    assert not records.undo("home-beta", "r-1").undone

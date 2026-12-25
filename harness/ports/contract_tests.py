"""Shared contract tests run against every port fake and real adapter (PRT-1)."""

from collections.abc import Callable

import pytest

from contracts.generated.homie_answer_1 import Answer
from harness.ports.clock import ClockPort
from harness.ports.errors import PatchOfflineError
from harness.ports.patch_link import PatchLinkPort
from harness.ports.storage import AppendRequest, EditRequest, StorePort

TEN_MIN_S = 600.0


def _check_entries_and_isolation(store: StorePort) -> None:
    req_a1 = AppendRequest("col-1", "alpha", dedupe=True, receipt_id="r-a1", now_s=100.0)
    req_b1 = AppendRequest("col-1", "beta", dedupe=True, receipt_id="r-b1", now_s=101.0)
    out_a1 = store.append_entry("home-1", req_a1, deadline_s=1.0)
    out_b1 = store.append_entry("home-2", req_b1, deadline_s=1.0)
    assert out_a1.added
    assert out_b1.added
    # Idempotent receipt retry and case-insensitive dedupe.
    assert not store.append_entry("home-1", req_a1, deadline_s=1.0).added
    dup = AppendRequest("col-1", "ALPHA", dedupe=True, receipt_id="r-a2", now_s=102.0)
    assert not store.append_entry("home-1", dup, deadline_s=1.0).added
    # Strict home isolation.
    assert [e.value for e in store.list_entries("home-1", "col-1", deadline_s=1.0)] == ["alpha"]
    assert [e.value for e in store.list_entries("home-2", "col-1", deadline_s=1.0)] == ["beta"]
    assert store.list_entries("home-1", "col-other", deadline_s=1.0) == []


def _check_edit_and_undo(store: StorePort) -> None:
    req_u1 = AppendRequest("col-1", "temp", dedupe=False, receipt_id="r-u1", now_s=200.0)
    req_u2 = AppendRequest("col-1", "edit-me", dedupe=False, receipt_id="r-u2", now_s=200.0)
    store.append_entry("home-1", req_u1, deadline_s=1.0)
    added_u2 = store.append_entry("home-1", req_u2, deadline_s=1.0)
    # Expired undo fails.
    expired = store.undo_entry("home-1", "r-u1", now_s=900.0, max_age_s=TEN_MIN_S, deadline_s=1.0)
    assert not expired.undone
    assert expired.reason == "expired"
    # Fresh undo succeeds on home-1 only.
    assert not store.undo_entry(
        "home-2", "r-u1", now_s=210.0, max_age_s=TEN_MIN_S, deadline_s=1.0
    ).undone
    removed = store.undo_entry("home-1", "r-u1", now_s=210.0, max_age_s=TEN_MIN_S, deadline_s=1.0)
    assert removed.undone
    # Edited entry refuses undo; editing missing entry returns False.
    edit_ok = EditRequest("col-1", added_u2.entry_id, "changed", now_s=220.0)
    assert store.edit_entry("home-1", edit_ok, deadline_s=1.0)
    assert not store.edit_entry(
        "home-1", EditRequest("col-1", "missing", "x", now_s=220.0), deadline_s=1.0
    )
    changed = store.undo_entry("home-1", "r-u2", now_s=230.0, max_age_s=TEN_MIN_S, deadline_s=1.0)
    assert not changed.undone
    assert changed.reason == "changed"


def run_store_contract_tests(make_store: Callable[[], StorePort]) -> None:
    """Verify multi-home storage, dedupe, undo, KV, and audit logs."""
    store = make_store()
    _check_entries_and_isolation(store)
    _check_edit_and_undo(store)
    store.put_kv("home-1", "ns", "k", "v1", deadline_s=1.0)
    store.put_kv("home-2", "ns", "k", "v2", deadline_s=1.0)
    assert store.get_kv("home-1", "ns", "k", deadline_s=1.0) == "v1"
    assert store.get_kv("home-2", "ns", "k", deadline_s=1.0) == "v2"
    assert store.delete_kv("home-1", "ns", "k", deadline_s=1.0)
    assert store.get_kv("home-1", "ns", "k", deadline_s=1.0) is None
    assert not store.delete_kv("home-1", "ns", "k", deadline_s=1.0)
    store.log_event("home-1", "write", "ok", now_s=300.0, deadline_s=1.0)
    assert len(store.read_events("home-1", deadline_s=1.0)) == 1
    assert store.read_events("home-2", deadline_s=1.0) == []


def run_clock_contract_tests(make_clock: Callable[[], ClockPort]) -> None:
    """Verify monotonic clock reads."""
    clock = make_clock()
    first = clock.now(deadline_s=1.0)
    second = clock.now(deadline_s=1.0)
    assert second >= first


def run_patch_link_contract_tests(
    make_link: Callable[[], tuple[PatchLinkPort, Callable[[str], None], Callable[[str], None]]],
) -> None:
    """Verify patch delivery and offline handling."""
    link, connect, disconnect = make_link()
    answer = Answer(format="homie.answer/1", request_id="r1", status="done", signal="ok")
    assert not link.is_connected("patch-1", deadline_s=1.0)
    with pytest.raises(PatchOfflineError):
        link.send_answer("patch-1", answer, deadline_s=1.0)
    connect("patch-1")
    assert link.is_connected("patch-1", deadline_s=1.0)
    link.send_answer("patch-1", answer, deadline_s=1.0)
    disconnect("patch-1")
    assert not link.is_connected("patch-1", deadline_s=1.0)

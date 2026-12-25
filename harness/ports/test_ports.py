"""Tests for harness/ports (PRT-1, PRT-2)."""

import inspect
from collections.abc import Callable
from typing import cast

import pytest

from contracts.generated.homie_answer_1 import Answer
from harness.ports.clock import ClockPort, FakeClock
from harness.ports.contract_tests import (
    run_clock_contract_tests,
    run_patch_link_contract_tests,
    run_store_contract_tests,
)
from harness.ports.errors import PortError, PortTimeoutError, StorageFullError
from harness.ports.patch_link import FakePatchLink, PatchLinkPort
from harness.ports.storage import AppendRequest, EditRequest, FakeStore, StorePort

PORTS: tuple[type[object], ...] = (StorePort, ClockPort, PatchLinkPort)
START_TIME = 50.0
ADVANCE_BY = 5.0
EXPECTED_TIME = 55.0


def _make_link() -> tuple[PatchLinkPort, Callable[[str], None], Callable[[str], None]]:
    link = FakePatchLink()
    return link, link.connect, link.disconnect


def test_prt1_every_port_has_a_fake_that_passes() -> None:
    run_store_contract_tests(FakeStore)
    run_clock_contract_tests(FakeClock)
    run_patch_link_contract_tests(_make_link)

    store = FakeStore()
    store.fail_full = True
    req = AppendRequest(collection="c", value="x", dedupe=False, receipt_id="r1", now_s=1.0)
    with pytest.raises(StorageFullError):
        store.append_entry("home-a", req, deadline_s=1.0)
    store.fail_full = False
    store.fail_timeout = True
    with pytest.raises(PortTimeoutError):
        store.list_entries("home-a", "c", deadline_s=1.0)

    clock = FakeClock(START_TIME)
    clock.advance(ADVANCE_BY)
    assert clock.now(deadline_s=1.0) == EXPECTED_TIME
    clock.fail_timeout = True
    with pytest.raises(PortTimeoutError):
        clock.now(deadline_s=1.0)

    link = FakePatchLink()
    link.connect("p1")
    link.fail_timeout = True
    answer = Answer(format="homie.answer/1", request_id="r1", status="done")
    with pytest.raises(PortTimeoutError):
        link.send_answer("p1", answer, deadline_s=1.0)
    with pytest.raises(PortTimeoutError):
        link.is_connected("p1", deadline_s=1.0)


def test_prt2_every_call_has_a_time_limit_and_named_failure() -> None:
    for port in PORTS:
        errors = getattr(port, "ERRORS", ())
        assert isinstance(errors, tuple)
        typed_errors = cast("tuple[object, ...]", errors)
        assert typed_errors, f"{port.__name__} must declare named ERRORS"
        for err in typed_errors:
            assert isinstance(err, type)
            assert issubclass(err, PortError)
        methods = [
            (name, member)
            for name, member in inspect.getmembers(port, predicate=inspect.isfunction)
            if not name.startswith("_")
        ]
        assert methods, f"{port.__name__} must declare at least one method"
        for name, fn in methods:
            sig = inspect.signature(fn)
            assert "deadline_s" in sig.parameters, f"{port.__name__}.{name} missing deadline_s"

    with pytest.raises(PortTimeoutError):
        FakeClock().now(deadline_s=0.0)
    with pytest.raises(PortTimeoutError):
        FakeStore().list_entries("home-a", "c", deadline_s=0.0)
    with pytest.raises(PortTimeoutError):
        FakePatchLink().is_connected("p1", deadline_s=0.0)


def test_prt1_same_tick_edit_refuses_undo_and_cross_home_isolation() -> None:
    store = FakeStore()
    req = AppendRequest("col-1", "alpha", dedupe=True, receipt_id="r-1", now_s=100.0)
    added = store.append_entry("home-1", req, deadline_s=1.0)
    # Same-value in a different collection must NOT be deduped.
    other_col = AppendRequest("col-2", "alpha", dedupe=True, receipt_id="r-2", now_s=100.0)
    assert store.append_entry("home-1", other_col, deadline_s=1.0).added

    # Edit at the exact same clock instant (100.0) must still bump revision and block undo.
    assert store.edit_entry(
        "home-1",
        EditRequest("col-1", added.entry_id, "edited", now_s=100.0),
        deadline_s=1.0,
    )
    # Cross-home edit must fail and leave home-1 intact.
    assert not store.edit_entry(
        "home-2",
        EditRequest("col-1", added.entry_id, "hijacked", now_s=100.0),
        deadline_s=1.0,
    )
    assert [e.value for e in store.list_entries("home-1", "col-1", deadline_s=1.0)] == ["edited"]
    undo = store.undo_entry("home-1", "r-1", now_s=100.0, max_age_s=600.0, deadline_s=1.0)
    assert not undo.undone
    assert undo.reason == "changed"
    # Erase home via StorePort.
    assert store.erase_home("home-1", deadline_s=1.0)
    assert store.is_home_erased("home-1", deadline_s=1.0)
    assert not store.is_home_erased("home-2", deadline_s=1.0)

"""Tests for harness/ports (PRT-1, PRT-2)."""

import inspect
from collections.abc import Callable
from typing import cast

import pytest

from contracts.generated.homie_answer_1 import Answer
from harness.ports.clock import ClockPort, FakeClock
from harness.ports.engine import (
    Allowance,
    BurstResult,
    EnginePort,
    FakeEngine,
    Goal,
    Offer,
    Outcome,
)
from harness.ports.errors import (
    EngineError,
    HomeErasedError,
    PortError,
    PortTimeoutError,
    ReceiptConflictError,
    StorageFullError,
)
from harness.ports.patch_link import FakePatchLink, PatchLinkPort
from harness.ports.storage import (
    AppendRequest,
    EditRequest,
    FakeStore,
    StorePort,
    UndoOutcome,
    UndoRequest,
    WriteOutcome,
)
from harness.ports.test_broken_stores import CROSS_HOME_RECEIPT_STORES
from harness.ports.test_shared import (
    run_clock_contract_tests,
    run_engine_contract_tests,
    run_patch_link_contract_tests,
    run_store_contract_tests,
    run_tool_contract_tests,
)
from harness.ports.tools import FakeTools, ToolPort

PORTS: tuple[type[object], ...] = (StorePort, ClockPort, PatchLinkPort, EnginePort, ToolPort)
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


ON_TIME = 1.0


def _add(store: FakeStore, home: str, collection: str, value: str, receipt: str) -> None:
    request = AppendRequest(collection, value, dedupe=False, receipt_id=receipt, now_s=1.0)
    store.append_entry(home, request, deadline_s=ON_TIME)


def test_prt1_a_reused_receipt_with_other_words_is_refused() -> None:
    store = FakeStore()
    _add(store, "home-a", "c", "milk", "req-1")
    with pytest.raises(ReceiptConflictError):
        _add(store, "home-a", "c", "soap", "req-1")
    with pytest.raises(ReceiptConflictError):
        _add(store, "home-a", "other", "milk", "req-1")
    assert [e.value for e in store.list_entries("home-a", "c", deadline_s=ON_TIME)] == ["milk"]


def test_prt1_an_erased_home_takes_no_new_writes() -> None:
    store = FakeStore()
    _add(store, "home-a", "c", "milk", "r1")
    store.erase_home("home-a", deadline_s=ON_TIME)
    with pytest.raises(HomeErasedError):
        _add(store, "home-a", "c", "soap", "r2")
    with pytest.raises(HomeErasedError):
        store.put_kv("home-a", "ns", "k", "v", deadline_s=ON_TIME)
    with pytest.raises(HomeErasedError):
        store.log_event("home-a", "t", "d", now_s=1.0, deadline_s=ON_TIME)
    assert store.list_entries("home-a", "c", deadline_s=ON_TIME) == []
    assert store.get_kv("home-a", "ns", "k", deadline_s=ON_TIME) is None


class _ErasesNothing(FakeStore):
    def erase_home(self, home_id: str, *, deadline_s: float) -> bool:
        self._guard(deadline_s, writing=True)
        self._erased.add(home_id)
        return True


class _ErasesOnlyEntries(FakeStore):
    def erase_home(self, home_id: str, *, deadline_s: float) -> bool:
        self._guard(deadline_s, writing=True)
        self._entries.pop(home_id, None)
        self._erased.add(home_id)
        return True


class _ErasesOtherHomes(FakeStore):
    def erase_home(self, home_id: str, *, deadline_s: float) -> bool:
        done = super().erase_home(home_id, deadline_s=deadline_s)
        self._entries.clear()
        self._kv.clear()
        self._events.clear()
        return done


class _SkipsChangeLog(FakeStore):
    def edit_entry(self, home_id: str, request: EditRequest, *, deadline_s: float) -> bool:
        plain = EditRequest(request.collection, request.entry_id, request.new_value, request.now_s)
        return super().edit_entry(home_id, plain, deadline_s=deadline_s)


class _ExtraLogLine(FakeStore):
    def log_event(
        self, home_id: str, event_type: str, detail: str, *, now_s: float, deadline_s: float
    ) -> None:
        super().log_event(home_id, event_type, detail, now_s=now_s, deadline_s=deadline_s)
        super().log_event(home_id, event_type, detail, now_s=now_s, deadline_s=deadline_s)


class _ReceiptCoversOtherWords(FakeStore):
    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        for existing in self._entries.get(home_id, []):
            if existing.receipt_id == request.receipt_id:
                return WriteOutcome(
                    added=False, entry_id=existing.entry_id, receipt_id=existing.receipt_id
                )
        return super().append_entry(home_id, request, deadline_s=deadline_s)


class _JudgesRepeatsByEditedWords(FakeStore):
    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        for existing in self._entries.get(home_id, []):
            if existing.receipt_id != request.receipt_id:
                continue
            if existing.collection == request.collection and existing.value == request.value:
                self._audit(home_id, request.audit_event, "existing", request.now_s)
                return WriteOutcome(
                    added=False, entry_id=existing.entry_id, receipt_id=existing.receipt_id
                )
            raise ReceiptConflictError("receipt already used for another entry")
        return super().append_entry(home_id, request, deadline_s=deadline_s)


class _WritesAfterErase(FakeStore):
    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        self._erased.discard(home_id)
        return super().append_entry(home_id, request, deadline_s=deadline_s)


BROKEN_STORES: dict[str, type[FakeStore]] = {
    "erase keeps all the data": _ErasesNothing,
    "erase keeps settings and log": _ErasesOnlyEntries,
    "erase also empties other homes": _ErasesOtherHomes,
    "a change leaves no log line": _SkipsChangeLog,
    "a log call writes two lines": _ExtraLogLine,
    "a reused receipt hides other words": _ReceiptCoversOtherWords,
    "an erased home takes new entries": _WritesAfterErase,
}

REPEAT_BROKEN_STORES: dict[str, type[FakeStore]] = {
    "a repeat is judged by edited words": _JudgesRepeatsByEditedWords,
}


@pytest.mark.parametrize("name", sorted(BROKEN_STORES))
def test_prt1_the_shared_store_tests_refuse_a_broken_store(name: str) -> None:
    with pytest.raises((AssertionError, pytest.fail.Exception)):
        run_store_contract_tests(BROKEN_STORES[name])


def test_prt1_a_repeat_is_judged_by_the_words_first_sent() -> None:
    store = FakeStore()
    _add(store, "home-a", "c", "milk", "r1")
    [entry] = store.list_entries("home-a", "c", deadline_s=ON_TIME)
    edit = EditRequest("c", entry.entry_id, "milk, 2 litres", now_s=2.0)
    assert store.edit_entry("home-a", edit, deadline_s=ON_TIME)
    # The first request, sent again after a time-out, is the same request: already there.
    repeat = AppendRequest("c", "milk", dedupe=False, receipt_id="r1", now_s=3.0)
    assert not store.append_entry("home-a", repeat, deadline_s=ON_TIME).added
    # Other words under that receipt are another request, even if they match the edit.
    with pytest.raises(ReceiptConflictError):
        _add(store, "home-a", "c", "milk, 2 litres", "r1")
    values = [e.value for e in store.list_entries("home-a", "c", deadline_s=ON_TIME)]
    assert values == ["milk, 2 litres"]


@pytest.mark.parametrize("name", sorted(REPEAT_BROKEN_STORES))
def test_prt1_the_shared_store_tests_refuse_a_store_that_judges_repeats_by_edits(
    name: str,
) -> None:
    with pytest.raises((AssertionError, pytest.fail.Exception)):
        run_store_contract_tests(REPEAT_BROKEN_STORES[name])


class _ForgetsReceiptsOnUndo(FakeStore):
    def undo_request(self, home_id: str, request: UndoRequest, *, deadline_s: float) -> UndoOutcome:
        outcome = super().undo_request(home_id, request, deadline_s=deadline_s)
        if outcome.undone:
            self._first.get(home_id, {}).pop(request.receipt_id, None)
        return outcome


def test_prt1_a_request_redelivered_after_its_undo_adds_nothing() -> None:
    store = FakeStore()
    first = AppendRequest(
        "c", "milk", dedupe=False, receipt_id="r1", now_s=1.0, audit_event=("add", "t")
    )
    assert store.append_entry("home-a", first, deadline_s=ON_TIME).added
    undo = store.undo_entry("home-a", "r1", now_s=2.0, max_age_s=600.0, deadline_s=ON_TIME)
    assert undo.undone
    replay = store.append_entry("home-a", first, deadline_s=ON_TIME)
    assert replay == WriteOutcome(added=False, entry_id="", receipt_id="r1")
    assert store.list_entries("home-a", "c", deadline_s=ON_TIME) == []
    with pytest.raises(ReceiptConflictError):
        _add(store, "home-a", "c", "soap", "r1")
    _add(store, "home-a", "c", "milk", "r2")
    assert [e.value for e in store.list_entries("home-a", "c", deadline_s=ON_TIME)] == ["milk"]
    details = [e.detail for e in store.read_events("home-a", deadline_s=ON_TIME)]
    assert details == ["t result=added", "t result=undone"]


def test_prt1_the_shared_store_tests_refuse_a_store_that_forgets_receipts_on_undo() -> None:
    with pytest.raises((AssertionError, pytest.fail.Exception)):
        run_store_contract_tests(_ForgetsReceiptsOnUndo)


def _make_engine(mode: str) -> tuple[EnginePort, Goal]:
    engine = FakeEngine()
    turn = [("demo.add", "shampoo")]
    engine.script = [turn, "Done."] if mode == "once" else [turn] * 10
    return engine, Goal("say so", "en", (Offer("demo.add", "adds"),))


def _make_tools() -> FakeTools:
    tools = FakeTools()
    tools.replies[("demo", "echo")] = "shampoo"
    return tools


def test_prt1_the_engine_and_tool_fakes_pass_their_shared_tests() -> None:
    run_engine_contract_tests(_make_engine)
    run_tool_contract_tests(_make_tools)


def test_prt2_a_broken_engine_or_slow_tool_fails_by_name() -> None:
    asked: list[str] = []

    def perform(ability_id: str, value: str) -> Outcome:
        asked.append(ability_id + value)
        return Outcome("done")

    engine = FakeEngine()
    engine.fail = EngineError("no model")
    with pytest.raises(EngineError):
        engine.burst(Goal("x", "en", ()), perform, max_rounds=1, deadline_s=1.0)
    tools = _make_tools()
    tools.fail_timeout = True
    with pytest.raises(PortTimeoutError):
        tools.call("demo", "echo", "x", deadline_s=1.0)
    assert tools.target_digest("demo", deadline_s=1.0)
    assert tools.target_digest("missing", deadline_s=1.0) == ""
    tools.targets["demo"] = "http://shop.local/mcp"
    assert tools.target_digest("demo", deadline_s=1.0)
    with pytest.raises(PortTimeoutError):
        tools.target_digest("demo", deadline_s=0.0)
    empty = FakeEngine()
    result = empty.burst(Goal("x", "en", ()), perform, max_rounds=1, deadline_s=1.0)
    assert result == BurstResult("finished")
    empty.script = [[("demo.add", "soap")]]
    empty.burst(Goal("x", "en", ()), perform, max_rounds=1, deadline_s=1.0)
    assert asked == ["demo.addsoap"]
    capped = FakeEngine()
    capped.turn_tokens = (0, 2)
    capped.script = ["too big"]
    low = Allowance(1.0, 0.0, 1_000_000.0)
    assert (
        capped.burst(
            Goal("x", "en", (), allowance=low), perform, max_rounds=1, deadline_s=1.0
        ).status
        == "limit"
    )
    assert Allowance(1.0, 1_000_000.0, 0.0).output_room(0, 0, 1) is None
    assert Allowance(1.0, 1_000_000.0, 0.0).output_room(0, 0, 2) == 0
    assert low.output_room(0, 0, 0) == 1


@pytest.mark.parametrize("name", sorted(CROSS_HOME_RECEIPT_STORES))
def test_prt1_the_shared_store_tests_refuse_a_store_that_mixes_receipts_across_homes(
    name: str,
) -> None:
    with pytest.raises((AssertionError, pytest.fail.Exception)):
        run_store_contract_tests(CROSS_HOME_RECEIPT_STORES[name])

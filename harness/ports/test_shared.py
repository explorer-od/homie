"""Shared contract tests run against every port fake and real adapter (PRT-1, PRT-2)."""

from collections.abc import Callable

import pytest

from contracts.generated.homie_answer_1 import Answer
from harness.ports.clock import ClockPort
from harness.ports.engine import EnginePort, Goal, Outcome
from harness.ports.errors import (
    HomeErasedError,
    PatchOfflineError,
    PortTimeoutError,
    ReceiptConflictError,
    ToolError,
)
from harness.ports.patch_link import PatchLinkPort
from harness.ports.storage import (
    AppendRequest,
    EditRequest,
    PutIfRequest,
    StorePort,
    UndoRequest,
    WriteOutcome,
)
from harness.ports.storage import AppendRequest, EditRequest, StorePort, UndoRequest
from harness.ports.tools import ToolPort

TEN_MIN_S = 600.0
ROUNDS = 3


def _check_entries_and_isolation(store: StorePort) -> None:
    req_a1 = AppendRequest(
        "col-1", "alpha", dedupe=True, receipt_id="r-a1", now_s=100.0, audit_event=("add", "c1")
    )
    req_b1 = AppendRequest("col-1", "beta", dedupe=True, receipt_id="r-b1", now_s=101.0)
    out_a1 = store.append_entry("home-1", req_a1, deadline_s=1.0)
    out_b1 = store.append_entry("home-2", req_b1, deadline_s=1.0)
    assert out_a1.added
    assert out_b1.added
    assert not store.append_entry("home-1", req_a1, deadline_s=1.0).added
    dup = AppendRequest("col-1", "ALPHA", dedupe=True, receipt_id="r-a2", now_s=102.0)
    assert not store.append_entry("home-1", dup, deadline_s=1.0).added
    # Same value in another collection is NOT deduped across collections.
    other = AppendRequest("col-2", "alpha", dedupe=True, receipt_id="r-a3", now_s=102.0)
    assert store.append_entry("home-1", other, deadline_s=1.0).added
    # A receipt repeated with other words or another collection is refused, not "already there".
    for reused in (
        AppendRequest("col-1", "soap", dedupe=False, receipt_id="r-a1", now_s=102.0),
        AppendRequest("col-3", "alpha", dedupe=False, receipt_id="r-a1", now_s=102.0),
    ):
        with pytest.raises(ReceiptConflictError):
            store.append_entry("home-1", reused, deadline_s=1.0)
    assert store.list_entries("home-1", "col-3", deadline_s=1.0) == []
    _check_repeat_after_edit(store)
    # Strict home isolation on reads and cross-home edits.
    assert [e.value for e in store.list_entries("home-1", "col-1", deadline_s=1.0)] == ["alpha"]
    assert [e.value for e in store.list_entries("home-2", "col-1", deadline_s=1.0)] == ["beta"]
    assert not store.edit_entry(
        "home-2", EditRequest("col-1", out_a1.entry_id, "hijack", now_s=103.0), deadline_s=1.0
    )
    assert [e.value for e in store.list_entries("home-1", "col-1", deadline_s=1.0)] == ["alpha"]


def _check_repeat_after_edit(store: StorePort) -> None:
    """A repeat is judged by the words first sent with its receipt, not by a later edit."""
    first = AppendRequest("col-4", "milk", dedupe=False, receipt_id="r-m1", now_s=103.0)
    made = store.append_entry("home-1", first, deadline_s=1.0)
    edit = EditRequest("col-4", made.entry_id, "milk, 2 litres", now_s=104.0)
    assert store.edit_entry("home-1", edit, deadline_s=1.0)
    try:
        again = store.append_entry("home-1", first, deadline_s=1.0)
    except ReceiptConflictError:
        pytest.fail("an honest repeat after an edit was refused")
    assert not again.added
    assert again.entry_id == made.entry_id
    edited = AppendRequest("col-4", "milk, 2 litres", dedupe=False, receipt_id="r-m1", now_s=105.0)
    with pytest.raises(ReceiptConflictError):
        store.append_entry("home-1", edited, deadline_s=1.0)
    assert [e.value for e in store.list_entries("home-1", "col-4", deadline_s=1.0)] == [
        "milk, 2 litres"
    ]


def _check_edit_and_undo(store: StorePort) -> None:
    req_u1 = AppendRequest("col-1", "temp", dedupe=False, receipt_id="r-u1", now_s=200.0)
    req_u2 = AppendRequest("col-1", "edit-me", dedupe=False, receipt_id="r-u2", now_s=200.0)
    store.append_entry("home-1", req_u1, deadline_s=1.0)
    added_u2 = store.append_entry("home-1", req_u2, deadline_s=1.0)
    # Wrong collection undo refused.
    wrong_col = store.undo_request(
        "home-1",
        UndoRequest("r-u1", now_s=205.0, max_age_s=TEN_MIN_S, collection="col-other"),
        deadline_s=1.0,
    )
    assert not wrong_col.undone
    assert wrong_col.reason == "wrong_collection"
    assert store.list_entries("home-1", "col-other", deadline_s=1.0) == []
    # Expired undo fails.
    expired = store.undo_entry("home-1", "r-u1", now_s=900.0, max_age_s=TEN_MIN_S, deadline_s=1.0)
    assert not expired.undone
    assert expired.reason == "expired"
    # Fresh undo succeeds on home-1 only.
    assert not store.undo_entry(
        "home-2", "r-u1", now_s=210.0, max_age_s=TEN_MIN_S, deadline_s=1.0
    ).undone
    removed = store.undo_request(
        "home-1",
        UndoRequest("r-u1", now_s=210.0, max_age_s=TEN_MIN_S, audit_event=("undo", "c1")),
        deadline_s=1.0,
    )
    assert removed.undone
    # Same-tick edit bumps revision and refuses undo.
    edit_ok = EditRequest(
        "col-1", added_u2.entry_id, "changed", now_s=200.0, audit_event=("edit", "c1")
    )
    assert store.edit_entry("home-1", edit_ok, deadline_s=1.0)
    assert not store.edit_entry(
        "home-1", EditRequest("col-1", "missing", "x", now_s=220.0), deadline_s=1.0
    )
    changed = store.undo_entry("home-1", "r-u2", now_s=200.0, max_age_s=TEN_MIN_S, deadline_s=1.0)
    assert not changed.undone
    assert changed.reason == "changed"


EXPECTED_HOME_1_LOG = [
    ("add", "c1 result=added"),
    ("add", "c1 result=existing"),
    ("undo", "c1 result=removed"),
    ("edit", "c1 result=updated"),
    ("write", "ok"),
]


def _log(store: StorePort, home_id: str) -> list[tuple[str, str]]:
    return [(e.event_type, e.detail) for e in store.read_events(home_id, deadline_s=1.0)]


def _values(store: StorePort, home_id: str, collection: str) -> list[str]:
    return [e.value for e in store.list_entries(home_id, collection, deadline_s=1.0)]


def _check_erase(store: StorePort) -> None:
    store.put_kv("home-1", "ns", "k2", "kept-until-erase", deadline_s=1.0)
    store.log_event("home-2", "write", "b", now_s=301.0, deadline_s=1.0)
    assert _values(store, "home-1", "col-1")
    assert store.erase_home("home-1", deadline_s=1.0)
    assert store.is_home_erased("home-1", deadline_s=1.0)
    assert not store.is_home_erased("home-2", deadline_s=1.0)
    # Every kind of data in the erased home is gone (REC-4) ...
    for collection in ("col-1", "col-2"):
        assert _values(store, "home-1", collection) == []
    assert store.get_kv("home-1", "ns", "k2", deadline_s=1.0) is None
    assert _log(store, "home-1") == []
    # ... and nothing of the other home is touched (REC-1).
    assert _values(store, "home-2", "col-1") == ["beta"]
    assert store.get_kv("home-2", "ns", "k", deadline_s=1.0) == "v2"
    assert _log(store, "home-2") == [("write", "b")]
    # An erased home takes no new data back.
    late = AppendRequest("col-1", "late", dedupe=False, receipt_id="r-late", now_s=302.0)
    with pytest.raises(HomeErasedError):
        store.append_entry("home-1", late, deadline_s=1.0)
    with pytest.raises(HomeErasedError):
        store.put_kv("home-1", "ns", "k3", "v", deadline_s=1.0)
    late_undo = UndoRequest("r-a3", now_s=303.0, max_age_s=TEN_MIN_S, audit_event=("undo", "c1"))
    assert not store.undo_request("home-1", late_undo, deadline_s=1.0).undone
    assert _values(store, "home-1", "col-1") == []
    assert store.get_kv("home-1", "ns", "k3", deadline_s=1.0) is None
    assert _log(store, "home-1") == []


def _check_replay_after_undo(store: StorePort) -> None:
    """A request redelivered after its undo adds nothing; only a fresh request adds it again."""
    first = AppendRequest(
        "col-1", "milk", dedupe=True, receipt_id="r-r1", now_s=400.0, audit_event=("add", "c3")
    )
    assert store.append_entry("home-3", first, deadline_s=1.0).added
    undo = UndoRequest("r-r1", now_s=401.0, max_age_s=TEN_MIN_S, audit_event=("undo", "c3"))
    assert store.undo_request("home-3", undo, deadline_s=1.0).undone
    replay = store.append_entry("home-3", first, deadline_s=1.0)
    assert not replay.added, "a redelivered request brought an undone entry back"
    assert replay.entry_id == ""
    assert replay.receipt_id == "r-r1"
    assert _values(store, "home-3", "col-1") == []
    # The receipt still carries the words first sent, so other words under it are refused.
    other = AppendRequest("col-1", "soap", dedupe=False, receipt_id="r-r1", now_s=402.0)
    with pytest.raises(ReceiptConflictError):
        store.append_entry("home-3", other, deadline_s=1.0)
    fresh = AppendRequest("col-1", "milk", dedupe=True, receipt_id="r-r2", now_s=403.0)
    assert store.append_entry("home-3", fresh, deadline_s=1.0).added
    assert _values(store, "home-3", "col-1") == ["milk"]
    assert _log(store, "home-3") == [
        ("add", "c3 result=added"),
        ("undo", "c3 result=removed"),
        ("add", "c3 result=undone"),
    ]


def _append_or_fail(store: StorePort, home_id: str, request: AppendRequest) -> WriteOutcome:
    try:
        return store.append_entry(home_id, request, deadline_s=1.0)
    except ReceiptConflictError:
        pytest.fail(f"{home_id} refused receipt {request.receipt_id} used by another home")


def _check_replay_after_undo_in_two_homes(store: StorePort) -> None:
    """One receipt id in two homes is two requests: an undo and its replay stay in one home."""
    milk = AppendRequest(
        "col-1", "milk", dedupe=True, receipt_id="r-s1", now_s=500.0, audit_event=("add", "c5")
    )
    soap = AppendRequest(
        "col-1", "soap", dedupe=True, receipt_id="r-s1", now_s=501.0, audit_event=("add", "c6")
    )
    assert _append_or_fail(store, "home-5", milk).added
    made = _append_or_fail(store, "home-6", soap)
    assert made.added
    undo = UndoRequest("r-s1", now_s=502.0, max_age_s=TEN_MIN_S, audit_event=("undo", "c5"))
    assert store.undo_request("home-5", undo, deadline_s=1.0).undone
    assert _values(store, "home-6", "col-1") == ["soap"]
    replay_5 = _append_or_fail(store, "home-5", milk)
    assert replay_5 == WriteOutcome(added=False, entry_id="", receipt_id="r-s1")
    replay_6 = _append_or_fail(store, "home-6", soap)
    assert replay_6 == WriteOutcome(added=False, entry_id=made.entry_id, receipt_id="r-s1")
    assert _values(store, "home-5", "col-1") == []
    assert _values(store, "home-6", "col-1") == ["soap"]
    assert _log(store, "home-5") == [
        ("add", "c5 result=added"),
        ("undo", "c5 result=removed"),
        ("add", "c5 result=undone"),
    ]
    assert _log(store, "home-6") == [
        ("add", "c6 result=added"),
        ("add", "c6 result=existing"),
    ]


def _check_conditional_put(store: StorePort) -> None:
    """A setting is written only over the value the writer read, in its own home only."""

    def put(home_id: str, expected: str | None, value: str, namespace: str = "ns") -> bool:
        request = PutIfRequest(namespace, "index", expected=expected, value=value)
        return store.put_kv_if(home_id, request, deadline_s=1.0)

    def now(home_id: str, namespace: str = "ns") -> str | None:
        return store.get_kv(home_id, namespace, "index", deadline_s=1.0)

    assert put("home-7", None, "a"), "a first write over no value was refused"
    assert now("home-7") == "a"
    for stale in (None, "", "b"):
        assert not put("home-7", stale, "lost"), f"a write over {stale!r} replaced 'a'"
    assert not put("home-7", "a", "lost", namespace="ns-2")
    assert not put("home-7", "", "lost", namespace="ns-2")
    assert now("home-7", "ns-2") is None
    assert not put("home-8", "a", "lost")
    assert now("home-8") is None
    assert put("home-8", None, "b")
    assert put("home-7", "a", "c")
    assert (now("home-7"), now("home-8")) == ("c", "b")
    for bad_deadline in (0.0, -1.0):
        with pytest.raises(PortTimeoutError):
            store.put_kv_if(
                "home-7", PutIfRequest("ns", "index", "c", "d"), deadline_s=bad_deadline
            )
    assert now("home-7") == "c"
    # home-1 is erased by now: neither a first value nor a change goes in.
    for expected in (None, "v1"):
        with pytest.raises(HomeErasedError):
            put("home-1", expected, "late")
    assert now("home-1") is None


def run_store_contract_tests(make_store: Callable[[], StorePort]) -> None:
    """Verify multi-home storage, dedupe, undo, KV and conditional KV, deadlines, erase, logs."""
    store = make_store()
    _check_entries_and_isolation(store)
    _check_edit_and_undo(store)
    store.put_kv("home-1", "ns", "k", "v1", deadline_s=1.0)
    store.put_kv("home-2", "ns", "k", "v2", deadline_s=1.0)
    assert store.get_kv("home-1", "ns", "k", deadline_s=1.0) == "v1"
    assert store.delete_kv("home-1", "ns", "k", deadline_s=1.0)
    assert store.get_kv("home-1", "ns", "k", deadline_s=1.0) is None
    assert store.get_kv("home-2", "ns", "k", deadline_s=1.0) == "v2"
    assert not store.delete_kv("home-1", "ns", "k", deadline_s=1.0)
    store.log_event("home-1", "write", "ok", now_s=300.0, deadline_s=1.0)
    assert _log(store, "home-1") == EXPECTED_HOME_1_LOG
    assert _log(store, "home-2") == []
    for bad_deadline in (0.0, -1.0):
        with pytest.raises(PortTimeoutError):
            store.list_entries("home-1", "col-1", deadline_s=bad_deadline)
    _check_replay_after_undo(store)
    _check_replay_after_undo_in_two_homes(store)
    _check_erase(store)
    _check_conditional_put(store)


def run_clock_contract_tests(make_clock: Callable[[], ClockPort]) -> None:
    """Verify monotonic clock reads and deadline enforcement."""
    clock = make_clock()
    first = clock.now(deadline_s=1.0)
    second = clock.now(deadline_s=1.0)
    assert second >= first
    for bad_deadline in (0.0, -1.0):
        with pytest.raises(PortTimeoutError):
            clock.now(deadline_s=bad_deadline)


def run_patch_link_contract_tests(
    make_link: Callable[[], tuple[PatchLinkPort, Callable[[str], None], Callable[[str], None]]],
) -> None:
    """Verify patch delivery, deadlines, and offline handling."""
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
    for bad_deadline in (0.0, -1.0):
        with pytest.raises(PortTimeoutError):
            link.is_connected("patch-1", deadline_s=bad_deadline)


def run_engine_contract_tests(make: Callable[[str], tuple[EnginePort, Goal]]) -> None:
    """``make`` gives an engine whose model will call the offered ability once, or forever."""
    engine, goal = make("once")
    asked: list[tuple[str, str]] = []

    def done(ability_id: str, value: str) -> Outcome:
        asked.append((ability_id, value))
        return Outcome("done", "saved")

    result = engine.burst(goal, done, max_rounds=6, deadline_s=5.0)
    assert result.status == "finished"
    assert asked == [(goal.offers[0].ability_id, "shampoo")]

    engine, goal = make("once")

    def wait(_ability_id: str, _value: str) -> Outcome:
        return Outcome("waiting")

    waited = engine.burst(goal, wait, max_rounds=6, deadline_s=5.0)
    assert waited.status == "waiting"

    engine, goal = make("forever")
    asked.clear()
    limited = engine.burst(goal, done, max_rounds=ROUNDS, deadline_s=5.0)
    assert limited.status == "limit"
    assert limited.rounds == ROUNDS
    assert len(asked) == ROUNDS

    engine, goal = make("once")
    with pytest.raises(PortTimeoutError):
        engine.burst(goal, done, max_rounds=6, deadline_s=0.0)


def run_tool_contract_tests(make: Callable[[], ToolPort]) -> None:
    """``make`` gives servers holding tool ``echo`` on connection ``demo``."""
    tools = make()
    assert tools.call("demo", "echo", "shampoo", deadline_s=5.0) == "shampoo"
    for connection, tool in (("demo", "missing"), ("nowhere", "echo")):
        with pytest.raises(ToolError):
            tools.call(connection, tool, "x", deadline_s=5.0)
    with pytest.raises(PortTimeoutError):
        tools.call("demo", "echo", "x", deadline_s=0.0)

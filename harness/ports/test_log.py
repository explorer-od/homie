"""Tests for the log port: what a line may hold, its fake, and its shared tests (PRT-1, PRT-2)."""

import inspect
import json
from collections.abc import Callable
from typing import Any

import pytest

from harness.ports.errors import PortTimeoutError
from harness.ports.log import EVENTS, UNFIT, FakeLog, LogLine, LogPort, Value, record_of

NOON_S = 1798372800.0
TRACE = "tr-0123456789ab"


def run_log_contract_tests(log: LogPort, read: Callable[[], list[dict[str, Value]]]) -> None:
    """Every log keeps whole lines in order, and never in silence loses one it was too late for."""
    log.write(LogLine(NOON_S, "request.arrived", TRACE, {"chars": 15}), deadline_s=1.0)
    log.write(LogLine(NOON_S + 0.25, "request.answered", TRACE, {"status": "done"}), deadline_s=1.0)
    log.flush(deadline_s=2.0)
    assert read() == [
        {
            "time": "2026-12-27T12:00:00.000Z",
            "level": "info",
            "trace": TRACE,
            "event": "request.arrived",
            "chars": 15,
        },
        {
            "time": "2026-12-27T12:00:00.250Z",
            "level": "info",
            "trace": TRACE,
            "event": "request.answered",
            "status": "done",
        },
    ]
    with pytest.raises(PortTimeoutError):
        log.write(LogLine(NOON_S, "answer.sent", TRACE), deadline_s=0.0)
    with pytest.raises(PortTimeoutError):
        log.flush(deadline_s=0.0)


def test_prt1_the_log_fake_passes_the_shared_tests() -> None:
    log = FakeLog()
    run_log_contract_tests(log, lambda: log.lines)


def test_prt2_the_log_port_has_time_limits_and_a_named_failure() -> None:
    assert LogPort.ERRORS == FakeLog.ERRORS == (PortTimeoutError,)
    for name in ("write", "flush"):
        assert "deadline_s" in inspect.signature(getattr(LogPort, name)).parameters
    log = FakeLog()
    log.fail_timeout = True
    with pytest.raises(PortTimeoutError):
        log.write(LogLine(NOON_S, "answer.sent"), deadline_s=1.0)
    assert log.lines == []


@pytest.mark.parametrize(
    ("event", "name", "value"),
    [
        ("request.arrived", "kind", "Shampoo is over"),
        ("request.arrived", "language", "marathi"),
        ("request.arrived", "patch", "Asha's bathroom"),
        ("request.arrived", "chars", "fifteen"),
        ("request.arrived", "chars", True),
        ("request.understood", "item", "two words"),
        ("gate.decided", "reason", "shampoo"),
        ("gate.decided", "verdict", 1),
        ("ability.ended", "repeat", "yes"),
        ("ability.ended", "error", "no such file: shampoo"),
        ("request.crashed", "place", "/home/asha/homie.py:3"),
        ("answer.sent", "text", "Shampoo"),
    ],
)
def test_prt1_a_value_that_does_not_fit_its_field_is_left_out_of_the_line(
    event: str, name: str, value: Any
) -> None:
    told = record_of(LogLine(NOON_S, event, TRACE, {name: value}))
    assert told[name] == UNFIT


def test_prt1_an_unknown_event_or_trace_never_reaches_the_line() -> None:
    told = record_of(LogLine(NOON_S, "Shampoo is over", "Asha", {"chars": 3}))
    assert (told["event"], told["trace"], told["chars"]) == (UNFIT, UNFIT, UNFIT)
    assert told["level"] == "error"


@pytest.mark.parametrize(
    ("event", "fields", "level"),
    [
        ("request.arrived", {}, "info"),
        ("gate.decided", {"verdict": "yes"}, "info"),
        ("gate.decided", {"verdict": "no"}, "warn"),
        ("ability.ended", {"status": "done"}, "info"),
        ("ability.ended", {"status": "uncertain"}, "error"),
        ("request.answered", {"status": "unsupported"}, "warn"),
        ("request.answered", {"status": "refused"}, "warn"),
        ("request.answered", {"status": "failed"}, "error"),
        ("request.crashed", {}, "error"),
        ("door.refused", {}, "warn"),
        ("log.lost", {}, "error"),
    ],
)
def test_prt1_a_line_is_as_serious_as_what_happened(
    event: str, fields: dict[str, Value], level: str
) -> None:
    assert record_of(LogLine(NOON_S, event, TRACE, fields))["level"] == level


def test_prt1_no_field_shares_a_name_with_the_start_of_every_line() -> None:
    assert EVENTS
    for _level, fields in EVENTS.values():
        assert not fields & {"time", "level", "trace", "event"}


@pytest.mark.parametrize("event", ["request.arrived", "no such event"])
def test_prt1_a_field_that_is_not_on_the_list_never_gives_its_name_away(event: str) -> None:
    told = record_of(LogLine(NOON_S, event, TRACE, {"Shampoo is over": "Shampoo", "soap": 1}))
    assert "hampoo" not in json.dumps(told)
    assert "soap" not in json.dumps(told)
    # The line still says that something did not belong.
    assert told[UNFIT] == UNFIT


def test_prt1_a_listed_field_a_line_does_not_have_is_not_made_up() -> None:
    told = record_of(LogLine(NOON_S, "answer.sent", TRACE))
    with pytest.raises(KeyError):
        assert told["chars"]

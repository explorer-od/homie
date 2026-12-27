"""Tests for what a log line about the AI engine may hold (PRT-1)."""

from typing import Any

import pytest

from harness.ports.log import UNFIT, LogLine, Value, record_of

NOON_S = 1798372800.0
USED: dict[str, Value] = {
    "status": "finished",
    "rounds": 2,
    "tokens_in": 1200,
    "tokens_out": 45,
    "cost": 0.0123,
    "ms": 800,
    "profile": "1",
}


def _told(**fields: Any) -> dict[str, Value]:
    return record_of(LogLine(NOON_S, "engine.ended", "tr-0123456789ab", fields))


def test_prt1_a_line_about_the_engine_says_what_it_used() -> None:
    told = _told(**USED)
    assert (told["event"], told["level"]) == ("engine.ended", "info")
    assert {name: told[name] for name in USED} == USED


@pytest.mark.parametrize(
    ("status", "level"),
    [("waiting", "info"), ("limit", "warn"), ("refused", "warn"), ("failed", "error")],
)
def test_prt1_an_engine_that_was_stopped_or_broke_stands_out(status: str, level: str) -> None:
    told = _told(status=status)
    assert (told["status"], told["level"]) == (status, level)


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("status", "it costs Rs 120"),
        ("reason", "shampoo"),
        ("error", "quota of asha@example.com"),
        ("cost", "Rs 120"),
        ("cost", 1),
        ("rounds", 1.5),
        ("profile", "Asha's own"),
        ("text", "It costs Rs 120."),
    ],
)
def test_prt1_a_line_about_the_engine_never_holds_what_it_said(name: str, value: Any) -> None:
    told = _told(**{name: value})
    assert (told["event"], told[name]) == ("engine.ended", UNFIT)


def test_prt1_an_engine_that_was_stopped_by_a_limit_says_which() -> None:
    assert _told(status="refused", reason="no_budget")["reason"] == "no_budget"

"""Tests for configurable skill-declared clarification units (016 R5)."""

from pathlib import Path

from harness.delivery.clarify import (
    Clarification,
    ClarificationBook,
    ReplyInput,
    bind_reply_text,
    is_valid_answer,
)
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService

_DELIVERY_DIR = Path(__file__).resolve().parent


def test_del_016_harness_delivery_contains_zero_hardcoded_shopping_units() -> None:
    """016 R5: Neither clarify.py nor clarify_units.py hardcodes shopping vocabulary."""
    text = (
        (_DELIVERY_DIR / "clarify.py").read_text(encoding="utf-8")
        + "\n"
        + (_DELIVERY_DIR / "clarify_units.py").read_text(encoding="utf-8")
    ).lower()
    for word in ("bottle", "pack", "sachet", "dozen", "shampoo"):
        assert word not in text, f"Found hardcoded shopping term {word!r} in harness/delivery/"


def test_del_016_custom_domain_units_validate_and_replace_across_restart() -> None:
    """016 R5: Skills declare their own units (thermostat, timer) and reject unrelated ones."""
    store = FakeStore()
    clock = FakeClock(1000.0)
    records = RecordsService(store, clock)
    book1 = ClarificationBook(records)

    thermostat_units = ("celsius", "fahrenheit", "c", "f")
    book1.ask(
        Clarification(
            home_id="home-1",
            conversation_id="conv-temp",
            question_id="q-temp",
            job_id="job-temp",
            patch_id="patch-1",
            prompt="Confirm thermostat 18 celsius?",
            options=(),
            expires_at=2000.0,
            original_text="set thermostat to 18 celsius",
            units=thermostat_units,
        )
    )

    book2 = ClarificationBook(RecordsService(store, clock))
    bad = book2.reply(
        ReplyInput(
            home_id="home-1",
            conversation_id="conv-temp",
            question_id="q-temp",
            text="2 bottles",
            now_s=1010.0,
            patch_id="patch-1",
        )
    )
    assert bad.status == "ambiguous"

    ok = book2.reply(
        ReplyInput(
            home_id="home-1",
            conversation_id="conv-temp",
            question_id="q-temp",
            text="22 celsius",
            now_s=1015.0,
            patch_id="patch-1",
        )
    )
    assert ok.status == "accepted"
    assert ok.units == thermostat_units
    assert (
        bind_reply_text(ok.original_text, ok.value, units=ok.units)
        == "set thermostat to 22 celsius"
    )


def test_del_016_timer_units_and_empty_units_accept_bare_numbers_only() -> None:
    """016 R5: Timer units replace cleanly; undeclared units accept bare numbers only."""
    timer_units = ("minutes", "seconds", "min", "sec")
    assert is_valid_answer("15 minutes", (), "set timer 10 minutes", units=timer_units)
    assert not is_valid_answer("2 packs", (), "set timer 10 minutes", units=timer_units)
    assert (
        bind_reply_text("set timer 10 minutes", "15 minutes", units=timer_units)
        == "set timer 15 minutes"
    )
    # Without declared units, shopping words are NOT inherited; bare numbers still work.
    assert not is_valid_answer("2 bottles", (), "save 1", units=("  ", ""))
    assert is_valid_answer("2", (), "save 1", units=())

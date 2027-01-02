"""Tests for generic durable ClockScheduler (CLK-1, CLK-2, CLK-3)."""

from harness.clock.scheduler import ClockScheduler, parse_duration_spec
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService


def test_clk1_schedule_survives_restart_and_fires_once_never_early() -> None:
    """CLK-1/CLK-3: A timer survives restart, never fires early, and fires exactly once."""
    store = FakeStore()
    clock = FakeClock(1_700_000_000.0)
    sched1 = ClockScheduler(RecordsService(store, clock), clock)

    assert parse_duration_spec("") is None
    assert parse_duration_spec("nonsense") is None
    assert parse_duration_spec("0 minutes") is None
    assert parse_duration_spec("999 hours") is None
    assert sched1.set("home-a", "nonsense") is None

    created = sched1.set("home-a", "10 minutes pasta", patch_id="patch-1")
    assert created is not None
    assert created.label == "pasta"
    assert len(sched1.list_active("home-a")) == 1
    assert sched1.list_active("home-b") == ()

    # Restart scheduler on the same persisted store; advance 9 min -> not due yet.
    clock.advance(540.0)
    sched2 = ClockScheduler(RecordsService(store, clock), clock)
    assert sched2.due("home-a") == ()

    # Advance 1 more minute -> another patch cannot steal it; pending_due does not consume it.
    clock.advance(60.0)
    assert sched2.pending_due("home-a", patch_id="patch-2") == ()
    pending = sched2.pending_due("home-a", patch_id="patch-1")
    assert len(pending) == 1
    assert pending[0].delivered is False
    # Calling pending_due again (e.g., after an interrupted send) still returns it!
    assert len(sched2.pending_due("home-a", patch_id="patch-1")) == 1
    assert sched2.mark_delivered("home-a", "missing-id") is False
    fired = sched2.due("home-a", patch_id="patch-1")
    assert sched2.mark_delivered("home-a", created.schedule_id) is False
    assert len(fired) == 1
    assert fired[0].schedule_id == created.schedule_id
    assert fired[0].late is False
    assert sched2.due("home-b") == ()

    # Second check and restart never fire a second time.
    assert sched2.due("home-a") == ()
    sched3 = ClockScheduler(RecordsService(store, clock), clock)
    assert sched3.due("home-a") == ()


def test_clk2_missed_schedule_fires_once_marked_late_and_cancel_prevents_firing() -> None:
    """CLK-2: Missed schedules fire once marked late; cancelled schedules never fire."""
    store = FakeStore()
    clock = FakeClock(1_700_000_000.0)
    sched = ClockScheduler(RecordsService(store, clock), clock)

    meds = sched.set("home-a", "take medicine in 5 minutes")
    tea = sched.set("home-a", "2 minutes tea")
    assert meds is not None
    assert tea is not None
    assert sched.cancel("home-a", "") is None
    assert sched.cancel("home-a", "nonexistent") is None
    cancelled = sched.cancel("home-a", "tea")
    assert cancelled is not None
    assert cancelled.schedule_id == tea.schedule_id
    assert sched.current_time().endswith("UTC")

    # Skip 20 minutes past both due times (missed while off): only meds fires, marked late.
    clock.advance(1200.0)
    sched2 = ClockScheduler(RecordsService(store, clock), clock)
    fired = sched2.due("home-a")
    assert [item.label for item in fired] == ["take medicine"]
    assert fired[0].late is True
    assert sched2.due("home-a") == ()

    # Missing record for a stale ID in index is skipped safely.
    records = RecordsService(store, clock)
    records.delete_kv("home-a", "clock_schedules", meds.schedule_id)
    assert sched2.list_active("home-a") == ()


def test_clk3_clock_uses_controlled_clock_port_without_sleeping() -> None:
    """CLK-3: Scheduler advances strictly with ClockPort and never sleeps."""
    clock = FakeClock(0.0)
    sched = ClockScheduler(RecordsService(FakeStore(), clock), clock)
    assert sched.current_time() == "00:00 UTC"
    clock.advance(3660.0)
    assert sched.current_time() == "01:01 UTC"

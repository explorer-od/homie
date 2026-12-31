"""Encrypted activity ledger and rupee limits store tests (007 T02, REC-1, REC-2, R1/R2/R7)."""

from unittest.mock import patch

import pytest

from contracts.generated.homie_activity_1 import Activity, ActivityEntriesItem
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageError
from harness.ports.storage import FakeStore
from harness.records.activity import DEFAULT_DAILY_LIMIT_INR, ActivityLedger, InvalidActivityError
from harness.records.service import RecordsService

DAY_0 = "2026-12-30"
DAY_1 = "2026-12-31"
DAY_2 = "2027-01-01"


def _ledger(
    home: str = "home-a", store: FakeStore | None = None
) -> tuple[ActivityLedger, RecordsService]:
    records = RecordsService(store or FakeStore(), FakeClock(1000.0))
    return ActivityLedger(records, home), records


def test_rec1_new_home_defaults_and_privacy_requires_owner_or_public() -> None:
    """R1/R2: New home starts at ₹50/day; ownerless non-public words are withheld by default."""
    ledger, _ = _ledger()
    snap = ledger.read_day(DAY_1)
    assert snap.daily_limit_inr == DEFAULT_DAILY_LIMIT_INR
    assert snap.total_limit_inr == 0
    assert snap.limit_reached is False

    ledger.record_entry(
        DAY_1,
        ActivityEntriesItem(entry_id="e-priv", timestamp=1, summary="Private", words="secret"),
        owner="asha",
    )
    ledger.record_entry(
        DAY_1,
        ActivityEntriesItem(entry_id="e-none", timestamp=2, summary="Unowned", words="hidden"),
    )
    ledger.record_entry(
        DAY_1,
        ActivityEntriesItem(entry_id="e-pub", timestamp=3, summary="Shared", words="milk"),
        public=True,
    )
    assert [e.words for e in ledger.read_day(DAY_1, viewer="asha").entries] == [
        "secret",
        "",
        "milk",
    ]
    assert [e.words for e in ledger.read_day(DAY_1, viewer="ravi").entries] == ["", "", "milk"]
    assert [e.words for e in ledger.read_day(DAY_1).entries] == ["", "", "milk"]

    for bad_home in ("", "   ", " home-a", "home-a "):
        bad, _ = _ledger(bad_home)
        with pytest.raises(InvalidActivityError):
            bad.read_day(DAY_1)


def test_rec2_revision_conflict_idempotent_topup_and_failed_write_handling() -> None:
    """R1/R3/REC-2: Top-ups verify day+amount on retry; stale revisions and failed writes fail."""
    store = FakeStore()
    ledger, records = _ledger(store=store)
    edit1 = Activity(
        format="homie.activity/1", revision=0, day=DAY_1, daily_limit_inr=80, total_limit_inr=500
    )
    assert ledger.save_limits(edit1) is True
    assert ledger.save_limits(edit1) is False
    assert ledger.save_limits(Activity(format="homie.activity/1", revision=1)) is True

    first = ledger.add_topup(DAY_1, 20.0, request_id="top-1", expected_revision=2)
    assert first is not None
    expected_topup = 20.0
    assert first.topup_today_inr == expected_topup
    reopened = ActivityLedger(RecordsService(store, FakeClock(1001.0)), "home-a")
    replay = reopened.add_topup(DAY_1, 20.0, request_id="top-1", expected_revision=2)
    assert replay is not None
    assert replay.topup_today_inr == expected_topup
    expected_eff = 70.0
    assert reopened.effective_daily_limit(DAY_1) == expected_eff

    # Reusing same request_id with a different day or amount is refused.
    with pytest.raises(InvalidActivityError, match="conflicting top-up"):
        reopened.add_topup(DAY_0, 20.0, request_id="top-1", expected_revision=3)
    with pytest.raises(InvalidActivityError, match="conflicting top-up"):
        reopened.add_topup(DAY_1, 30.0, request_id="top-1", expected_revision=3)

    assert reopened.add_topup(DAY_1, 20.0, request_id="top-2", expected_revision=2) is None
    with patch.object(type(records), "put_kv_if", return_value=False):
        assert ledger.add_topup(DAY_1, 20.0, request_id="top-fail", expected_revision=3) is None
        with pytest.raises(StorageError):
            ledger.record_entry(
                DAY_1,
                ActivityEntriesItem(entry_id="e-fail", timestamp=1, summary="Fail", cost_inr=5.0),
            )
    assert ledger.read_limits(DAY_1).topup_today_inr == expected_topup

    extra = Activity.model_validate(
        {"format": "homie.activity/1", "revision": 3, "daily_limit_inr": 90, "sneaky": True}
    )
    with pytest.raises(InvalidActivityError):
        ledger.save_limits(extra)
    with pytest.raises(InvalidActivityError):
        ledger.add_topup(DAY_1, 0, request_id="top-0", expected_revision=3)
    with pytest.raises(InvalidActivityError):
        ledger.read_day("bad-day")


def test_rec1_per_date_spend_survives_late_prior_day_updates_across_midnight() -> None:
    """R1/R2: Late completion or top-up for yesterday never zeroes today's recorded spend."""
    ledger, _ = _ledger()
    ledger.record_entry(
        DAY_1,
        ActivityEntriesItem(entry_id="e-today", timestamp=2000, summary="Today", cost_inr=45.0),
    )
    ledger.record_entry(
        DAY_0,
        ActivityEntriesItem(entry_id="e-late", timestamp=1000, summary="Late", cost_inr=10.0),
    )
    rev = ledger.read_limits(DAY_1).revision
    assert ledger.add_topup(DAY_0, 20.0, request_id="late-top", expected_revision=rev) is not None

    expected_today = 45.0
    expected_yesterday = 10.0
    expected_total = 55.0
    assert ledger.read_day(DAY_1).spent_today_inr == expected_today
    assert ledger.read_day(DAY_0).spent_today_inr == expected_yesterday
    assert ledger.read_day(DAY_1).spent_total_inr == expected_total
    assert ledger.read_day(DAY_2).spent_today_inr == 0.0
    assert ledger.read_day(DAY_2).spent_total_inr == expected_total


def test_rec2_exclusive_reservation_hold_enforcement_and_overrun_flagging() -> None:
    """Only first claimant gets dispatch authority; settlement requires hold and flags overruns."""
    store = FakeStore()
    ledger, _ = _ledger(store=store)
    assert ledger.save_limits(
        Activity(
            format="homie.activity/1",
            revision=0,
            day=DAY_1,
            daily_limit_inr=50.0,
            total_limit_inr=55.0,
        )
    )
    first = ledger.reserve_budget(DAY_1, 1.0, reservation_id="res-a")
    assert first.allowed is True
    # Duplicate same-ID caller (even after reopen) gets allowed=False (no second dispatch).
    reopened = ActivityLedger(RecordsService(store, FakeClock(1002.0)), "home-a")
    dup = reopened.reserve_budget(DAY_1, 1.0, reservation_id="res-a")
    assert dup.allowed is False
    assert dup.reason == "duplicate_reservation"
    # Conflicting amount or day on same ID is refused.
    with pytest.raises(InvalidActivityError, match="conflicting reservation"):
        reopened.reserve_budget(DAY_1, 40.0, reservation_id="res-a")
    with pytest.raises(InvalidActivityError, match="conflicting reservation"):
        reopened.reserve_budget(DAY_0, 1.0, reservation_id="res-a")

    # Settling without a live hold or on wrong day is refused.
    overrun_entry = ActivityEntriesItem(entry_id="e-ov", timestamp=2, summary="Over", cost_inr=51.0)
    with pytest.raises(InvalidActivityError, match="missing active reservation"):
        reopened.settle_reservation(DAY_1, "no-such-hold", overrun_entry)
    with pytest.raises(InvalidActivityError, match="reservation day mismatch"):
        reopened.settle_reservation(DAY_0, "res-a", overrun_entry)

    # Settling ₹51 against ₹1 hold records actual spend accurately AND flags overrun.
    settled = reopened.settle_reservation(DAY_1, "res-a", overrun_entry)
    expected_overrun = 51.0
    assert settled.spent_today_inr == expected_overrun
    assert settled.limit_reached is True
    overruns = reopened.read_overruns()
    assert len(overruns) == 1
    assert overruns[0].reservation_id == "res-a"
    assert overruns[0].held_inr == 1.0
    assert overruns[0].actual_inr == expected_overrun
    # Re-settling is idempotent; re-reserving a settled ID is denied with already_settled.
    assert reopened.settle_reservation(DAY_1, "res-a", overrun_entry).spent_today_inr == (
        expected_overrun
    )
    again = reopened.reserve_budget(DAY_1, 1.0, reservation_id="res-a")
    assert again.allowed is False
    assert again.reason == "already_settled"


def test_rec2_settled_receipts_survive_beyond_200_display_entries_across_days_and_restart() -> None:
    """Replay protection is persisted independently of the 200-entry display history cap."""
    store = FakeStore()
    ledger, _ = _ledger(store=store)
    count = 201
    for i in range(count):
        rid = str(i)
        day = DAY_1 if i < count - 1 else DAY_2
        assert ledger.reserve_budget(day, 0.01, reservation_id=rid).allowed is True
        entry = ActivityEntriesItem(entry_id=rid, timestamp=1000 + i, summary="ok", cost_inr=0.01)
        ledger.settle_reservation(day, rid, entry)
    reopened = ActivityLedger(RecordsService(store, FakeClock(2000.0)), "home-a")
    replay_same_day = reopened.reserve_budget(DAY_1, 0.01, reservation_id="0")
    replay_next_day = reopened.reserve_budget(DAY_2, 0.01, reservation_id="0")
    assert replay_same_day.allowed is False
    assert replay_same_day.reason == "already_settled"
    assert replay_next_day.allowed is False
    assert replay_next_day.reason == "already_settled"


def test_rec2_reservation_limits_release_and_write_conflicts() -> None:
    """Reservations respect daily/total caps, release cleanly, and fail on store conflicts."""
    ledger, records = _ledger()
    assert ledger.save_limits(
        Activity(
            format="homie.activity/1",
            revision=0,
            day=DAY_1,
            daily_limit_inr=50.0,
            total_limit_inr=55.0,
        )
    )
    ledger.record_entry(
        DAY_1, ActivityEntriesItem(entry_id="e-0", timestamp=1, summary="Init", cost_inr=50.0)
    )
    assert ledger.reserve_budget(DAY_1, 1.0, reservation_id="res-d").reason == "daily_limit"
    rev = ledger.read_limits(DAY_1).revision
    assert ledger.add_topup(DAY_1, 20.0, request_id="t-1", expected_revision=rev) is not None
    assert ledger.reserve_budget(DAY_1, 10.0, reservation_id="res-t").reason == "total_limit"
    assert ledger.reserve_budget(DAY_1, 4.0, reservation_id="res-rel").allowed is True
    assert ledger.release_reservation(DAY_1, "res-rel") is True
    assert ledger.release_reservation(DAY_1, "res-rel") is False
    with pytest.raises(InvalidActivityError):
        ledger.reserve_budget(DAY_1, -1.0, reservation_id="res-neg")
    with (
        patch.object(type(records), "put_kv_if", return_value=False),
        pytest.raises(StorageError),
    ):
        ledger.reserve_budget(DAY_1, 1.0, reservation_id="res-c1")
    assert ledger.reserve_budget(DAY_1, 1.0, reservation_id="res-c2").allowed is True
    with patch.object(type(records), "put_kv_if", return_value=False):
        with pytest.raises(StorageError):
            ledger.settle_reservation(
                DAY_1,
                "res-c2",
                ActivityEntriesItem(entry_id="e-c2", timestamp=3, summary="c2", cost_inr=1.0),
            )
        with pytest.raises(StorageError):
            ledger.release_reservation(DAY_1, "res-c2")


def test_rec1_persistence_home_isolation_corruption_and_erasure() -> None:
    """Data survives reopen, stays isolated per home, rejects corruption, and erases cleanly."""
    store = FakeStore()
    rec1 = RecordsService(store, FakeClock(1000.0))
    home_a = ActivityLedger(rec1, "home-a")
    home_b = ActivityLedger(rec1, "home-b")
    home_a.record_entry(
        DAY_1,
        ActivityEntriesItem(entry_id="e-a", timestamp=1000, summary="Added milk", cost_inr=10.0),
    )
    assert home_b.read_day(DAY_1).entries == []

    rec2 = RecordsService(store, FakeClock(1000.0))
    reopened = ActivityLedger(rec2, "home-a")
    expected_cost = 10.0
    assert reopened.read_day(DAY_1).spent_today_inr == expected_cost

    rec2.erase_home("home-a")
    with pytest.raises(StorageError):
        reopened.read_day(DAY_1)

    home_b2 = ActivityLedger(rec2, "home-b")
    rec2.put_kv("home-b", "activity", "state", "{broken")
    with pytest.raises(StorageError):
        home_b2.read_day(DAY_1)
    rec2.put_kv("home-b", "activity", "state", "[]")
    with pytest.raises(StorageError):
        home_b2.read_day(DAY_1)
    rec2.put_kv("home-b", "activity", "state", '{"days": []}')
    with pytest.raises(StorageError):
        home_b2.read_day(DAY_1)

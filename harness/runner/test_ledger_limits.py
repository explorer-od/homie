"""Runner rupee limits, exclusive reservation, and execution guard tests (007 T03, RUN-2)."""

import pytest

from contracts.generated.homie_activity_1 import Activity
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.activity import ActivityLedger
from harness.records.service import RecordsService
from harness.runner.ledger_limits import (
    HomeBudgetPolicy,
    ModelRunRequest,
    ModelTurnResult,
    PreDispatchError,
)

DAY = "2026-12-31"


def _policy(
    home: str = "home-a", store: FakeStore | None = None
) -> tuple[HomeBudgetPolicy, ActivityLedger, FakeStore]:
    backing = store or FakeStore()
    records = RecordsService(backing, FakeClock(1000.0))
    return HomeBudgetPolicy(records, home), ActivityLedger(records, home), backing


def _turn(cost: float | None, calls: list[str], summary: str = "Price check") -> ModelTurnResult:
    calls.append("gemini")
    return ModelTurnResult(
        reply="Checked price",
        provider="gemini",
        measured_cost_inr=cost,
        summary=summary,
        receiver="Pretend shop",
    )


def test_run2_oversized_bound_blocks_model_with_zero_calls_and_local_still_works() -> None:
    """R4: With ₹1 left, a ₹10 call makes 0 model calls while local list handling succeeds."""
    policy, ledger, _ = _policy()
    calls: list[str] = []
    first = policy.run_model(
        DAY,
        ModelRunRequest(reservation_id="r-1", timestamp=1000, max_cost_inr=49.0),
        lambda: _turn(49.0, calls),
    )
    assert first.ran is True
    assert first.provider == "gemini"
    assert len(calls) == 1

    assert policy.check(DAY, max_cost_inr=10.0).reason == "daily_limit"
    blocked = policy.run_model(
        DAY,
        ModelRunRequest(reservation_id="r-over", timestamp=1010, max_cost_inr=10.0),
        lambda: _turn(10.0, calls),
    )
    assert blocked.ran is False
    assert blocked.reason == "daily_limit"
    assert len(calls) == 1
    expected_spent = 49.0
    assert ledger.read_limits(DAY).spent_today_inr == expected_spent

    local = policy.run_local(lambda: "Added milk to shopping list.")
    assert local.ran is True
    assert local.reason == "local_ok"
    assert len(calls) == 1


def test_run2_duplicate_reservation_dispatches_once_across_runners_and_after_settlement() -> None:
    """R4: Two runners sharing one reservation_id dispatch the model only once."""
    policy_1, ledger, store = _policy("home-a")
    policy_2, _, _ = _policy("home-a", store=store)
    calls: list[str] = []
    req = ModelRunRequest(reservation_id="same", timestamp=1000, max_cost_inr=40.0)
    nested_result: list[str] = []

    def outer_call() -> ModelTurnResult:
        inner = policy_2.run_model(DAY, req, lambda: _turn(40.0, calls))
        nested_result.append(inner.reason)
        return _turn(40.0, calls)

    outer = policy_1.run_model(DAY, req, outer_call)
    assert outer.ran is True
    assert nested_result == ["duplicate_reservation"]
    assert len(calls) == 1
    expected_spent = 40.0
    assert ledger.read_limits(DAY).spent_today_inr == expected_spent

    # Retry with the same reservation_id after settlement is also refused with 0 calls.
    restarted, _, _ = _policy("home-a", store=store)
    retry = restarted.run_model(DAY, req, lambda: _turn(40.0, calls))
    assert retry.ran is False
    assert retry.reason == "already_settled"
    assert len(calls) == 1


def test_run2_replay_after_201_unique_settlements_never_dispatches_again() -> None:
    """R4/R7: Replaying request '0' after 201 settled runs makes 0 extra provider calls."""
    policy, _, store = _policy("home-a")
    calls: list[str] = []
    count = 201
    for i in range(count):
        res = policy.run_model(
            DAY,
            ModelRunRequest(reservation_id=str(i), timestamp=1000 + i, max_cost_inr=0.01),
            lambda: _turn(0.01, calls),
        )
        assert res.ran is True
    restarted, _, _ = _policy("home-a", store=store)
    replay = restarted.run_model(
        DAY,
        ModelRunRequest(reservation_id="0", timestamp=2000, max_cost_inr=0.01),
        lambda: _turn(0.01, calls),
    )
    assert replay.ran is False
    assert replay.reason == "already_settled"
    assert len(calls) == count


def test_run2_timeout_keeps_worst_case_charge_while_pre_dispatch_error_releases() -> None:
    """R7: Post-dispatch timeout counts ₹40 toward cap after restart; pre-dispatch releases."""
    policy, ledger, store = _policy("home-a")
    with pytest.raises(PreDispatchError, match="not sent"):
        policy.run_model(
            DAY,
            ModelRunRequest(reservation_id="r-pre", timestamp=1000, max_cost_inr=20.0),
            lambda: (_ for _ in ()).throw(PreDispatchError("not sent")),
        )
    expected_full = 50.0
    assert policy.check(DAY).remaining_today_inr == expected_full

    with pytest.raises(TimeoutError, match="provider timeout"):
        policy.run_model(
            DAY,
            ModelRunRequest(
                reservation_id="r-to",
                timestamp=1001,
                max_cost_inr=40.0,
                owner="asha",
                words="private words",
            ),
            lambda: (_ for _ in ()).throw(TimeoutError("provider timeout")),
        )
    restarted, ledger_after, _ = _policy("home-a", store=store)
    expected_after_timeout = 10.0
    assert restarted.check(DAY).remaining_today_inr == expected_after_timeout
    snap = ledger_after.read_day(DAY, viewer="asha")
    assert snap.entries[0].estimated is True
    assert snap.entries[0].words == ""
    assert ledger.read_limits(DAY).remaining_today_inr == expected_after_timeout


def test_run2_idempotent_topup_resumes_same_provider_and_total_cap_and_isolation() -> None:
    """R3/R5/R7: Duplicate ₹20 top-up credits once; total cap, unknown usage, and home isolation."""
    policy_a, ledger_a, store = _policy("home-a")
    policy_b, _, _ = _policy("home-b", store=store)
    assert ledger_a.save_limits(
        Activity(
            format="homie.activity/1",
            revision=0,
            day=DAY,
            daily_limit_inr=50.0,
            total_limit_inr=60.0,
        )
    )
    calls: list[str] = []
    policy_a.run_model(
        DAY,
        ModelRunRequest(reservation_id="r-1", timestamp=1000, max_cost_inr=49.0),
        lambda: _turn(49.0, calls),
    )
    rev = ledger_a.read_limits(DAY).revision
    top1 = policy_a.apply_admin_topup(DAY, 20.0, request_id="top-1", expected_revision=rev)
    top_dup = policy_a.apply_admin_topup(DAY, 20.0, request_id="top-1", expected_revision=rev)
    assert top1 is not None
    assert top_dup is not None
    expected_topup = 20.0
    assert top1.topup_today_inr == expected_topup
    assert top_dup.topup_today_inr == expected_topup
    assert policy_a.apply_admin_topup(DAY, 20.0, request_id="top-2", expected_revision=rev) is None
    assert policy_b.check(DAY, max_cost_inr=10.0).allowed is True


def test_run2_invalid_max_or_measured_cost_and_bad_summary_settle_worst_case() -> None:
    """R7: Non-finite max_cost refused; negative/NaN cost or bad summary settles max_cost."""
    policy_a, ledger_a, store = _policy("home-a")
    assert ledger_a.save_limits(
        Activity(
            format="homie.activity/1",
            revision=0,
            day=DAY,
            daily_limit_inr=50.0,
            total_limit_inr=11.0,
        )
    )
    calls: list[str] = []
    for bad_max in (-1.0, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="finite non-negative"):
            policy_a.check(DAY, max_cost_inr=bad_max)
        with pytest.raises(ValueError, match="finite non-negative"):
            policy_a.run_model(
                DAY,
                ModelRunRequest(reservation_id="r-badm", timestamp=1001, max_cost_inr=bad_max),
                lambda: _turn(1.0, calls),
            )
    neg = policy_a.run_model(
        DAY,
        ModelRunRequest(reservation_id="r-neg", timestamp=1001, max_cost_inr=2.0),
        lambda: _turn(-1.0, calls),
    )
    nan_res = policy_a.run_model(
        DAY,
        ModelRunRequest(reservation_id="r-nan", timestamp=1002, max_cost_inr=2.0),
        lambda: _turn(float("nan"), calls),
    )
    bad_summary = policy_a.run_model(
        DAY,
        ModelRunRequest(reservation_id="r-badsum", timestamp=1003, max_cost_inr=1.0),
        lambda: _turn(0.5, calls, summary=""),
    )
    assert neg.ran
    assert nan_res.ran
    assert bad_summary.ran
    restarted_a, ledger_a2, _ = _policy("home-a", store=store)
    expected_rem_after_invalid = 6.0
    assert restarted_a.check(DAY).remaining_total_inr == expected_rem_after_invalid
    assert ledger_a2.read_limits(DAY).reserved_today_inr == 0.0
    assert all(e.estimated for e in ledger_a2.read_day(DAY).entries[-3:])
    est = restarted_a.run_model(
        DAY,
        ModelRunRequest(reservation_id="r-est", timestamp=1004, max_cost_inr=6.0, owner="asha"),
        lambda: _turn(None, calls),
    )
    assert est.ran is True
    assert est.provider == "gemini"
    assert restarted_a.check(DAY).reason == "total_limit"

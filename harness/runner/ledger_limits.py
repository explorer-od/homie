"""Per-home rupee limit enforcement, exclusive reservation, and admin top-up (007 T03, RUN-2)."""

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, cast

from pydantic import ValidationError

from contracts.generated.homie_activity_1 import Activity, ActivityEntriesItem
from harness.records.activity import ActivityLedger, ReservationReason
from harness.records.service import RecordsService

RunReason = ReservationReason | Literal["local_ok"]


class PreDispatchError(RuntimeError):
    """Confirmed zero-cost failure raised before the provider accepts a call."""


@dataclass(frozen=True)
class LimitCheck:
    """Result of checking a home's daily and total rupee caps against a worst-case bound."""

    allowed: bool
    reason: Literal["ok", "daily_limit", "total_limit"]
    remaining_today_inr: float
    remaining_total_inr: float | None


@dataclass(frozen=True)
class ModelTurnResult:
    """Outcome returned by an engine call before settlement."""

    reply: str
    provider: str
    measured_cost_inr: float | None
    summary: str
    receiver: str = ""


@dataclass(frozen=True)
class BudgetedRunResult:
    """Outcome of running a model turn or local handler under rupee budget enforcement."""

    ran: bool
    reason: RunReason
    reply: str
    provider: str
    activity: Activity | None


@dataclass(frozen=True)
class ModelRunRequest:
    """Inputs for one budget-guarded model execution."""

    reservation_id: str
    timestamp: int
    max_cost_inr: float
    owner: str = ""
    words: str = ""
    public: bool = False


def _validate_max_cost(max_cost_inr: float) -> float:
    if type(max_cost_inr) is bool or not math.isfinite(max_cost_inr) or max_cost_inr < 0:
        raise ValueError("max_cost_inr must be a finite non-negative number")
    return float(max_cost_inr)


def _valid_measured_cost(raw: object) -> float | None:
    if type(raw) in (int, float):
        num = float(cast("int | float", raw))
        if math.isfinite(num) and num >= 0:
            return num
    return None


@dataclass(frozen=True)
class HomeBudgetPolicy:
    """Enforces per-home daily/total rupee caps without ever switching inference providers (R5)."""

    records: RecordsService
    home: str

    def _ledger(self) -> ActivityLedger:
        return ActivityLedger(self.records, self.home)

    def check(self, day: str, *, max_cost_inr: float = 0.0) -> LimitCheck:
        """Return whether a call up to max_cost_inr fits within daily and total caps."""
        bound = _validate_max_cost(max_cost_inr)
        status = self._ledger().read_limits(day)
        if status.remaining_today_inr <= 0 or status.remaining_today_inr < bound:
            return LimitCheck(
                allowed=False,
                reason="daily_limit",
                remaining_today_inr=status.remaining_today_inr,
                remaining_total_inr=status.remaining_total_inr,
            )
        if status.remaining_total_inr is not None and (
            status.remaining_total_inr <= 0 or status.remaining_total_inr < bound
        ):
            return LimitCheck(
                allowed=False,
                reason="total_limit",
                remaining_today_inr=status.remaining_today_inr,
                remaining_total_inr=status.remaining_total_inr,
            )
        return LimitCheck(
            allowed=True,
            reason="ok",
            remaining_today_inr=status.remaining_today_inr,
            remaining_total_inr=status.remaining_total_inr,
        )

    def _settle_uncertain(
        self, ledger: ActivityLedger, day: str, request: ModelRunRequest, bound: float
    ) -> Activity:
        uncertain = ActivityEntriesItem(
            entry_id=request.reservation_id,
            timestamp=request.timestamp,
            summary="Uncertain model call outcome",
            cost_inr=bound,
            estimated=True,
            words="",
        )
        return ledger.settle_reservation(
            day, request.reservation_id, uncertain, owner=request.owner
        )

    def run_model(
        self,
        day: str,
        request: ModelRunRequest,
        call_model: Callable[[], ModelTurnResult],
    ) -> BudgetedRunResult:
        """Claim exclusive budget before dispatch; settle worst-case on timeout or bad output."""
        bound = _validate_max_cost(request.max_cost_inr)
        ledger = self._ledger()
        reserved = ledger.reserve_budget(day, bound, reservation_id=request.reservation_id)
        if not reserved.allowed:
            return BudgetedRunResult(
                ran=False, reason=reserved.reason, reply="", provider="", activity=None
            )
        try:
            turn = call_model()
        except PreDispatchError:
            ledger.release_reservation(day, request.reservation_id)
            raise
        except Exception:
            self._settle_uncertain(ledger, day, request, bound)
            raise
        measured = _valid_measured_cost(turn.measured_cost_inr)
        estimated = measured is None
        cost = bound if measured is None else measured
        try:
            entry = ActivityEntriesItem(
                entry_id=request.reservation_id,
                timestamp=request.timestamp,
                summary=turn.summary,
                receiver=turn.receiver,
                cost_inr=cost,
                estimated=estimated,
                words=request.words,
            )
        except ValidationError:
            activity = self._settle_uncertain(ledger, day, request, bound)
            return BudgetedRunResult(
                ran=True, reason="ok", reply=turn.reply, provider=turn.provider, activity=activity
            )
        activity = ledger.settle_reservation(
            day,
            request.reservation_id,
            entry,
            owner=request.owner,
            public=request.public,
        )
        return BudgetedRunResult(
            ran=True, reason="ok", reply=turn.reply, provider=turn.provider, activity=activity
        )

    def run_local(self, handle_local: Callable[[], str]) -> BudgetedRunResult:
        """Run a local list or known-phrase handler even when the model is at its cap (R4)."""
        return BudgetedRunResult(
            ran=True, reason="local_ok", reply=handle_local(), provider="local", activity=None
        )

    def apply_admin_topup(
        self, day: str, amount_inr: float, *, request_id: str, expected_revision: int
    ) -> Activity | None:
        """Forward idempotent, revision-checked admin top-up so the same provider resumes."""
        return self._ledger().add_topup(
            day, amount_inr, request_id=request_id, expected_revision=expected_revision
        )

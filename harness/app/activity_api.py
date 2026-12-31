"""Server-side Money & Activity endpoints and privacy-safe developer logging (007 T04)."""

import math
from collections.abc import Callable
from datetime import UTC, datetime
from typing import cast

from pydantic import ValidationError

from contracts.generated.homie_activity_1 import Activity, ActivityEntriesItem
from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_request_1 import Request
from harness.app.answers import plain
from harness.app.request_log import RequestLog
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import ClockPort
from harness.records.activity import ActivityLedger, InvalidActivityError
from harness.records.service import RecordsService
from harness.runner.ledger_limits import (
    BudgetedRunResult,
    HomeBudgetPolicy,
    ModelRunRequest,
    ModelTurnResult,
)
from harness.runner.runner import receipt_for

HTTP_OK = 200
HTTP_BAD_REQUEST = 400
HTTP_FORBIDDEN = 403
HTTP_CONFLICT = 409

# Server-owned fields (day, spent_*, limit_reached, entries) are never writable via POST /limits.
_WRITABLE_KEYS = frozenset(
    {"revision", "daily_limit_inr", "total_limit_inr", "topup_today_inr", "request_id"}
)


def _is_phone(caller: VerifiedCaller) -> bool:
    return caller.role in ("admin", "member") or caller.approver


def _is_admin(caller: VerifiedCaller) -> bool:
    return caller.role == "admin" or caller.approver


def _parse_int(value: object) -> int | None:
    if type(value) is int and value >= 0:
        return value
    if type(value) is float and math.isfinite(value) and value.is_integer() and value >= 0:
        return int(value)
    return None


def _parse_nonneg_float(value: object) -> float | None:
    if type(value) in (int, float):
        try:
            num = float(cast("int | float", value))
        except OverflowError:
            return None
        if math.isfinite(num) and num >= 0:
            return num
    return None


class ActivityService:
    """Connects verified phone callers to ActivityLedger, HomeBudgetPolicy, and RequestLog."""

    def __init__(self, records: RecordsService, clock: ClockPort, told: RequestLog) -> None:
        self._records = records
        self._clock = clock
        self._told = told

    def today(self) -> str:
        """Return the current UTC calendar day (YYYY-MM-DD)."""
        now_s = self._clock.now(deadline_s=1.0)
        return datetime.fromtimestamp(now_s, tz=UTC).strftime("%Y-%m-%d")

    def budget_for(self, home_id: str) -> HomeBudgetPolicy:
        """Return the per-home runner budget policy."""
        return HomeBudgetPolicy(self._records, home_id)

    def run_engine_job(
        self,
        caller: VerifiedCaller,
        request: Request,
        start_job: Callable[[], Answer],
        read_cost: Callable[[], tuple[float, float]],
    ) -> Answer:
        """Gate production engine dispatch by home ledger and settle real/worst-case spend."""
        today = self.today()
        ledger = ActivityLedger(self._records, caller.home_id)
        status = ledger.read_limits(today)
        before, max_cost = read_cost()
        remaining = status.remaining_today_inr
        if status.remaining_total_inr is not None:
            remaining = min(remaining, status.remaining_total_inr)
        bound = min(max_cost, remaining) if max_cost > 0 else remaining
        receipt = receipt_for(caller.home_id, caller.patch_id, request.request_id)
        res = ledger.reserve_budget(today, max(0.0, bound), reservation_id=receipt)
        if not res.allowed:
            if res.reason == "already_settled":
                return start_job()
            self._told.trail(caller, request.request_id).say(
                "engine.ended", status="limit", reason="no_budget", cost=0.0
            )
            text = (
                "Total spending limit reached."
                if res.reason == "total_limit"
                else "Daily spending limit reached."
            )
            return plain(request.request_id, request.language, "refused", text)
        now = int(self._clock.now(deadline_s=1.0))
        try:
            answer = start_job()
        except Exception:
            after, _ = read_cost()
            worst = max(bound, 0.0, after - before)
            entry = ActivityEntriesItem(
                entry_id=receipt,
                timestamp=now,
                summary="Model request",
                cost_inr=worst,
                estimated=True,
                words="",
            )
            ledger.settle_reservation(today, receipt, entry, owner=caller.person)
            raise
        after, _ = read_cost()
        entry = ActivityEntriesItem(
            entry_id=receipt,
            timestamp=now,
            summary="Model request",
            cost_inr=max(0.0, after - before),
            estimated=False,
            words="",
        )
        ledger.settle_reservation(today, receipt, entry, owner=caller.person)
        return answer

    def read_activity(self, caller: VerifiedCaller, day: str = "") -> tuple[int, dict[str, object]]:
        """Handle GET /activity for an authenticated phone caller (R2)."""
        if not _is_phone(caller):
            self._told.trail(caller, "activity:read").say("request.refused", reason="not_allowed")
            return HTTP_FORBIDDEN, {"error": "phone_required"}
        target_day = day.strip() or self.today()
        ledger = ActivityLedger(self._records, caller.home_id)
        try:
            snap = ledger.read_day(target_day, viewer=caller.person)
        except InvalidActivityError:
            return HTTP_BAD_REQUEST, {"error": "invalid_day"}
        self._told.trail(caller, f"activity:{target_day}").say(
            "request.answered", status="done", ms=0
        )
        return HTTP_OK, cast("dict[str, object]", snap.model_dump())

    def _apply_topup(
        self,
        caller: VerifiedCaller,
        body: dict[str, object],
        target_day: str,
        revision: int,
    ) -> tuple[int, dict[str, object]]:
        if "daily_limit_inr" in body or "total_limit_inr" in body:
            return HTTP_BAD_REQUEST, {"error": "mixed_edit"}
        amount = _parse_nonneg_float(body.get("topup_today_inr"))
        req_id = body.get("request_id")
        if amount is None or amount <= 0 or not isinstance(req_id, str) or not req_id.strip():
            return HTTP_BAD_REQUEST, {"error": "invalid_topup"}
        try:
            updated = self.budget_for(caller.home_id).apply_admin_topup(
                target_day, amount, request_id=req_id, expected_revision=revision
            )
        except (InvalidActivityError, ValidationError):
            return HTTP_BAD_REQUEST, {"error": "invalid_topup"}
        trail = self._told.trail(caller, f"limits:{req_id}")
        if updated is None:
            trail.say("request.refused", reason="changed")
            return HTTP_CONFLICT, {"error": "revision_conflict"}
        trail.say("request.answered", status="done", ms=0)
        return HTTP_OK, cast("dict[str, object]", updated.model_dump())

    def _apply_limits(
        self,
        caller: VerifiedCaller,
        body: dict[str, object],
        target_day: str,
        revision: int,
    ) -> tuple[int, dict[str, object]]:
        ledger = ActivityLedger(self._records, caller.home_id)
        current = ledger.read_limits(target_day)
        daily = (
            _parse_nonneg_float(body["daily_limit_inr"])
            if "daily_limit_inr" in body
            else current.daily_limit_inr
        )
        total = (
            _parse_nonneg_float(body["total_limit_inr"])
            if "total_limit_inr" in body
            else current.total_limit_inr
        )
        if daily is None or total is None:
            return HTTP_BAD_REQUEST, {"error": "invalid_limits"}
        try:
            edit = Activity(
                format="homie.activity/1",
                revision=revision,
                day=target_day,
                daily_limit_inr=daily,
                total_limit_inr=total,
            )
        except ValidationError:
            return HTTP_BAD_REQUEST, {"error": "invalid_limits"}
        trail = self._told.trail(caller, f"limits:{target_day}:{revision}")
        if not ledger.save_limits(edit):
            trail.say("request.refused", reason="changed")
            return HTTP_CONFLICT, {"error": "revision_conflict"}
        snap = ledger.read_day(target_day, viewer=caller.person)
        trail.say("request.answered", status="done", ms=0)
        return HTTP_OK, cast("dict[str, object]", snap.model_dump())

    def edit_limits(
        self, caller: VerifiedCaller, body: dict[str, object]
    ) -> tuple[int, dict[str, object]]:
        """Handle admin-only POST /limits edits and daily top-ups on the server day (R1, R3)."""
        if not _is_admin(caller):
            self._told.trail(caller, "limits:denied").say("request.refused", reason="not_allowed")
            return HTTP_FORBIDDEN, {"error": "admin_required"}
        if set(body) - _WRITABLE_KEYS:
            return HTTP_BAD_REQUEST, {"error": "forbidden_field"}
        revision = _parse_int(body.get("revision"))
        if revision is None:
            return HTTP_BAD_REQUEST, {"error": "invalid_revision"}
        target_day = self.today()
        if "topup_today_inr" in body:
            return self._apply_topup(caller, body, target_day, revision)
        if "daily_limit_inr" in body or "total_limit_inr" in body:
            return self._apply_limits(caller, body, target_day, revision)
        return HTTP_BAD_REQUEST, {"error": "empty_edit"}

    def run_budgeted_model(
        self,
        caller: VerifiedCaller,
        request: ModelRunRequest,
        call_model: Callable[[], ModelTurnResult],
        *,
        day: str = "",
    ) -> BudgetedRunResult:
        """Run a budgeted model turn with private summary scrubbing and settled-cost logs."""
        target_day = day.strip() or self.today()
        owned = ModelRunRequest(
            reservation_id=request.reservation_id,
            timestamp=request.timestamp,
            max_cost_inr=request.max_cost_inr,
            owner=caller.person,
            words=request.words,
            public=request.public,
        )

        def scrubbed() -> ModelTurnResult:
            turn = call_model()
            if request.public:
                return turn
            return ModelTurnResult(
                reply=turn.reply,
                provider=turn.provider,
                measured_cost_inr=turn.measured_cost_inr,
                summary="Private request",
                receiver="",
            )

        result = self.budget_for(caller.home_id).run_model(target_day, owned, scrubbed)
        trail = self._told.trail(caller, request.reservation_id)
        if result.ran:
            entries = (
                ActivityLedger(self._records, caller.home_id)
                .read_day(target_day, viewer=caller.person)
                .entries
            )
            matched = next(
                (e for e in reversed(entries) if e.entry_id == request.reservation_id), None
            )
            settled_cost = float(matched.cost_inr) if matched is not None else request.max_cost_inr
            trail.say(
                "engine.ended",
                status="finished",
                cost=settled_cost,
                profile=result.provider,
            )
        else:
            trail.say("engine.ended", status="limit", reason="no_budget", cost=0.0)
        return result

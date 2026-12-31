"""Encrypted per-home activity ledger and rupee limits store (007 T02, REC-1, REC-2)."""

import json
import re
from dataclasses import dataclass
from typing import Any, Literal, cast

from contracts.generated.homie_activity_1 import Activity, ActivityEntriesItem
from harness.ports.errors import StorageError
from harness.records.service import RecordsService

DEFAULT_DAILY_LIMIT_INR = 50.0
MAX_ENTRIES = 200
_NAMESPACE = "activity"
_STATE_KEY = "state"
_DAY_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

ReservationReason = Literal[
    "ok", "daily_limit", "total_limit", "duplicate_reservation", "already_settled"
]


class InvalidActivityError(ValueError):
    """Invalid home scope, calendar day, request ID, limit edit, hold, or top-up amount."""


@dataclass(frozen=True)
class LimitStatus:
    """Limits-only snapshot for one home and calendar day (without reading entries)."""

    day: str
    revision: int
    daily_limit_inr: float
    total_limit_inr: float
    topup_today_inr: float
    spent_today_inr: float
    reserved_today_inr: float
    spent_total_inr: float
    reserved_total_inr: float
    remaining_today_inr: float
    remaining_total_inr: float | None
    limit_reached: bool


@dataclass(frozen=True)
class ReservationOutcome:
    """Result of atomically claiming exclusive worst-case budget before an engine call."""

    allowed: bool
    reason: ReservationReason
    remaining_today_inr: float
    remaining_total_inr: float | None


@dataclass(frozen=True)
class OverrunRecord:
    """Recorded settlement where actual cost exceeded the reserved hold."""

    reservation_id: str
    day: str
    held_inr: float
    actual_inr: float


def _check_day(day: str) -> str:
    if not _DAY_RE.fullmatch(day):
        raise InvalidActivityError("day must be YYYY-MM-DD")
    return day


def _check_token(value: str, label: str) -> str:
    if not value or value != value.strip():
        raise InvalidActivityError(f"invalid {label}")
    return value


def _default_state() -> dict[str, Any]:
    return {
        "revision": 0,
        "daily_limit_inr": DEFAULT_DAILY_LIMIT_INR,
        "total_limit_inr": 0.0,
        "spent_total_inr": 0.0,
        "days": {},
        "topup_receipts": {},
        "reservations": {},
        "settled_ids": [],
        "overruns": [],
    }


def _day_bucket(state: dict[str, Any], day: str) -> dict[str, Any]:
    days = cast("dict[str, dict[str, Any]]", state["days"])
    bucket = days.get(day)
    if bucket is None:
        fresh: dict[str, Any] = {"spent_inr": 0.0, "topup_inr": 0.0, "entries": []}
        days[day] = fresh
        return fresh
    return bucket


def _status_from_state(state: dict[str, Any], day: str) -> LimitStatus:
    days = cast("dict[str, dict[str, Any]]", state["days"])
    bucket = days.get(day, {})
    daily_limit = float(state["daily_limit_inr"])
    total_limit = float(state["total_limit_inr"])
    topup_today = float(bucket.get("topup_inr", 0.0))
    spent_today = float(bucket.get("spent_inr", 0.0))
    spent_total = float(state["spent_total_inr"])
    reservations = cast("dict[str, dict[str, Any]]", state["reservations"])
    res_today = sum(float(r["amount_inr"]) for r in reservations.values() if r["day"] == day)
    res_total = sum(float(r["amount_inr"]) for r in reservations.values())
    rem_today = max(0.0, daily_limit + topup_today - spent_today - res_today)
    rem_total = max(0.0, total_limit - spent_total - res_total) if total_limit > 0 else None
    reached = rem_today <= 0 or (rem_total is not None and rem_total <= 0)
    return LimitStatus(
        day=day,
        revision=int(state["revision"]),
        daily_limit_inr=daily_limit,
        total_limit_inr=total_limit,
        topup_today_inr=topup_today,
        spent_today_inr=spent_today,
        reserved_today_inr=res_today,
        spent_total_inr=spent_total,
        reserved_total_inr=res_total,
        remaining_today_inr=rem_today,
        remaining_total_inr=rem_total,
        limit_reached=reached,
    )


def _activity_from_state(
    state: dict[str, Any], day: str, *, viewer: str = "", include_entries: bool = True
) -> Activity:
    status = _status_from_state(state, day)
    entries: list[dict[str, Any]] = []
    if include_entries:
        days = cast("dict[str, dict[str, Any]]", state["days"])
        for row in cast("list[dict[str, Any]]", days.get(day, {}).get("entries", [])):
            owner = str(row.get("owner", ""))
            is_public = bool(row.get("public", False))
            item = dict(cast("dict[str, Any]", row["entry"]))
            if not is_public and (not owner or owner != viewer):
                item["words"] = ""
            entries.append(item)
    return Activity.model_validate(
        {
            "format": "homie.activity/1",
            "revision": status.revision,
            "day": day,
            "daily_limit_inr": status.daily_limit_inr,
            "total_limit_inr": status.total_limit_inr,
            "topup_today_inr": status.topup_today_inr,
            "spent_today_inr": status.spent_today_inr,
            "spent_total_inr": status.spent_total_inr,
            "limit_reached": status.limit_reached,
            "entries": entries,
        }
    )


def _outcome(
    *, allowed: bool, reason: ReservationReason, status: LimitStatus
) -> ReservationOutcome:
    return ReservationOutcome(
        allowed=allowed,
        reason=reason,
        remaining_today_inr=status.remaining_today_inr,
        remaining_total_inr=status.remaining_total_inr,
    )


@dataclass(frozen=True)
class ActivityLedger:
    """Stores per-home rupee limits, exclusive reservations, and daily activity atomically."""

    records: RecordsService
    home: str

    def _home(self) -> str:
        return _check_token(self.home, "home identifier")

    def _load(self) -> tuple[str | None, dict[str, Any]]:
        raw = self.records.get_kv(self._home(), _NAMESPACE, _STATE_KEY)
        if raw is None:
            return None, _default_state()
        try:
            loaded = json.loads(raw)
        except ValueError:
            raise StorageError("unreadable activity state") from None
        if not isinstance(loaded, dict):
            raise StorageError("unreadable activity state")
        data = cast("dict[str, Any]", loaded)
        if not isinstance(data.get("days"), dict):
            raise StorageError("unreadable activity state")
        return raw, data

    def _commit(self, old_raw: str | None, state: dict[str, Any], day: str) -> bool:
        _activity_from_state(state, day, include_entries=False)
        return self.records.put_kv_if(
            self._home(), _NAMESPACE, _STATE_KEY, old_raw, json.dumps(state)
        )

    def read_limits(self, day: str) -> LimitStatus:
        """Read limits and remaining balances without deserializing activity entries."""
        clean_day = _check_day(day)
        _, state = self._load()
        return _status_from_state(state, clean_day)

    def read_overruns(self) -> tuple[OverrunRecord, ...]:
        """Return settlements where actual cost exceeded the reserved hold for reconciliation."""
        _, state = self._load()
        rows = cast("list[dict[str, Any]]", state.get("overruns", []))
        return tuple(
            OverrunRecord(
                reservation_id=str(r["reservation_id"]),
                day=str(r["day"]),
                held_inr=float(r["held_inr"]),
                actual_inr=float(r["actual_inr"]),
            )
            for r in rows
        )

    def effective_daily_limit(self, day: str) -> float:
        """Return today's effective daily rupee cap including any admin top-up."""
        status = self.read_limits(day)
        return status.daily_limit_inr + status.topup_today_inr

    def read_day(self, day: str, *, viewer: str = "") -> Activity:
        """Read limits and day entries, showing words only to owner or when explicitly public."""
        clean_day = _check_day(day)
        _, state = self._load()
        return _activity_from_state(state, clean_day, viewer=viewer, include_entries=True)

    def save_limits(self, edit: Activity) -> bool:
        """Save updated daily/total limits using optimistic revision locking."""
        if edit.model_extra:
            raise InvalidActivityError("unknown field in activity edit")
        raw, state = self._load()
        if int(state["revision"]) != edit.revision:
            return False
        day = _check_day(edit.day) if edit.day else "1970-01-01"
        state["daily_limit_inr"] = float(edit.daily_limit_inr)
        state["total_limit_inr"] = float(edit.total_limit_inr)
        state["revision"] = int(state["revision"]) + 1
        return self._commit(raw, state, day)

    def add_topup(
        self, day: str, amount_inr: float, *, request_id: str, expected_revision: int
    ) -> Activity | None:
        """Apply an idempotent, revision-checked admin daily top-up; None on conflict."""
        clean_day = _check_day(day)
        clean_req = _check_token(request_id, "request_id")
        if amount_inr <= 0:
            raise InvalidActivityError("top-up amount must be positive")
        raw, state = self._load()
        receipts = cast("dict[str, dict[str, Any]]", state["topup_receipts"])
        existing = receipts.get(clean_req)
        if existing is not None:
            if str(existing["day"]) != clean_day or float(existing["amount_inr"]) != float(
                amount_inr
            ):
                raise InvalidActivityError("conflicting top-up request_id")
            return _activity_from_state(state, clean_day, include_entries=False)
        if int(state["revision"]) != expected_revision:
            return None
        bucket = _day_bucket(state, clean_day)
        bucket["topup_inr"] = float(bucket["topup_inr"]) + float(amount_inr)
        receipts[clean_req] = {"day": clean_day, "amount_inr": float(amount_inr)}
        state["revision"] = int(state["revision"]) + 1
        if not self._commit(raw, state, clean_day):
            return None
        return _activity_from_state(state, clean_day, include_entries=False)

    def record_entry(
        self, day: str, entry: ActivityEntriesItem, *, owner: str = "", public: bool = False
    ) -> Activity:
        """Atomically persist one activity entry and update per-day and total spend."""
        clean_day = _check_day(day)
        raw, state = self._load()
        bucket = _day_bucket(state, clean_day)
        bucket["spent_inr"] = float(bucket["spent_inr"]) + float(entry.cost_inr)
        entries = cast("list[dict[str, Any]]", bucket["entries"])
        entries.append({"owner": owner, "public": public, "entry": entry.model_dump()})
        bucket["entries"] = entries[-MAX_ENTRIES:]
        state["spent_total_inr"] = float(state["spent_total_inr"]) + float(entry.cost_inr)
        state["revision"] = int(state["revision"]) + 1
        if not self._commit(raw, state, clean_day):
            raise StorageError("activity write conflict")
        return _activity_from_state(state, clean_day, include_entries=False)

    def reserve_budget(
        self, day: str, max_cost_inr: float, *, reservation_id: str
    ) -> ReservationOutcome:
        """Atomically grant exclusive dispatch authority for worst-case rupees."""
        clean_day = _check_day(day)
        clean_id = _check_token(reservation_id, "reservation_id")
        if max_cost_inr < 0:
            raise InvalidActivityError("reservation cost cannot be negative")
        raw, state = self._load()
        status = _status_from_state(state, clean_day)
        if clean_id in cast("list[str]", state["settled_ids"]):
            return _outcome(allowed=False, reason="already_settled", status=status)
        reservations = cast("dict[str, dict[str, Any]]", state["reservations"])
        existing = reservations.get(clean_id)
        if existing is not None:
            if str(existing["day"]) != clean_day or float(existing["amount_inr"]) != float(
                max_cost_inr
            ):
                raise InvalidActivityError("conflicting reservation parameters")
            return _outcome(allowed=False, reason="duplicate_reservation", status=status)
        if status.remaining_today_inr <= 0 or status.remaining_today_inr < max_cost_inr:
            return _outcome(allowed=False, reason="daily_limit", status=status)
        if status.remaining_total_inr is not None and (
            status.remaining_total_inr <= 0 or status.remaining_total_inr < max_cost_inr
        ):
            return _outcome(allowed=False, reason="total_limit", status=status)
        reservations[clean_id] = {"day": clean_day, "amount_inr": float(max_cost_inr)}
        state["revision"] = int(state["revision"]) + 1
        if not self._commit(raw, state, clean_day):
            raise StorageError("activity write conflict")
        return _outcome(allowed=True, reason="ok", status=_status_from_state(state, clean_day))

    def settle_reservation(
        self,
        day: str,
        reservation_id: str,
        entry: ActivityEntriesItem,
        *,
        owner: str = "",
        public: bool = False,
    ) -> Activity:
        """Atomically settle a live hold, recording actual spend and flagging any overrun."""
        clean_day = _check_day(day)
        clean_id = _check_token(reservation_id, "reservation_id")
        raw, state = self._load()
        settled = cast("list[str]", state["settled_ids"])
        if clean_id in settled:
            return _activity_from_state(state, clean_day, include_entries=False)
        reservations = cast("dict[str, dict[str, Any]]", state["reservations"])
        hold = reservations.get(clean_id)
        if hold is None:
            raise InvalidActivityError("missing active reservation")
        if str(hold["day"]) != clean_day:
            raise InvalidActivityError("reservation day mismatch")
        held_inr = float(hold["amount_inr"])
        reservations.pop(clean_id)
        if float(entry.cost_inr) > held_inr:
            overruns = cast("list[dict[str, Any]]", state.get("overruns", []))
            overruns.append(
                {
                    "reservation_id": clean_id,
                    "day": clean_day,
                    "held_inr": held_inr,
                    "actual_inr": float(entry.cost_inr),
                }
            )
            state["overruns"] = overruns[-MAX_ENTRIES:]
        bucket = _day_bucket(state, clean_day)
        bucket["spent_inr"] = float(bucket["spent_inr"]) + float(entry.cost_inr)
        entries = cast("list[dict[str, Any]]", bucket["entries"])
        entries.append({"owner": owner, "public": public, "entry": entry.model_dump()})
        bucket["entries"] = entries[-MAX_ENTRIES:]
        state["spent_total_inr"] = float(state["spent_total_inr"]) + float(entry.cost_inr)
        state["settled_ids"] = [*settled, clean_id]
        state["revision"] = int(state["revision"]) + 1
        if not self._commit(raw, state, clean_day):
            raise StorageError("activity write conflict")
        return _activity_from_state(state, clean_day, include_entries=False)

    def release_reservation(self, day: str, reservation_id: str) -> bool:
        """Atomically release an unused budget reservation."""
        clean_day = _check_day(day)
        clean_id = _check_token(reservation_id, "reservation_id")
        raw, state = self._load()
        reservations = cast("dict[str, dict[str, Any]]", state["reservations"])
        if clean_id not in reservations:
            return False
        reservations.pop(clean_id)
        state["revision"] = int(state["revision"]) + 1
        if not self._commit(raw, state, clean_day):
            raise StorageError("activity write conflict")
        return True

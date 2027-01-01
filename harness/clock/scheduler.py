"""Durable home-scoped scheduler using ClockPort and encrypted RecordsService (CLK-1..3)."""

import json
import re
import secrets
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

from harness.ports.clock import ClockPort
from harness.records.service import RecordsService

CLOCK_NAMESPACE = "clock_schedules"
CLOCK_INDEX_KEY = "_ids"
LATE_THRESHOLD_S = 60.0
MAX_DURATION_S = 7 * 24 * 3600

_UNIT_SECONDS: dict[str, int] = {
    "s": 1,
    "sec": 1,
    "secs": 1,
    "second": 1,
    "seconds": 1,
    "m": 60,
    "min": 60,
    "mins": 60,
    "minute": 60,
    "minutes": 60,
    "h": 3600,
    "hr": 3600,
    "hrs": 3600,
    "hour": 3600,
    "hours": 3600,
}
_UNITS_ALT = "|".join(sorted(_UNIT_SECONDS, key=len, reverse=True))
_LEAD_RE = re.compile(
    rf"^(?P<num>\d+)\s*(?P<unit>{_UNITS_ALT})(?:\s+(?P<label>.+))?$",
    re.IGNORECASE,
)
_IN_RE = re.compile(
    rf"^(?P<label>.+?)\s+in\s+(?P<num>\d+)\s*(?P<unit>{_UNITS_ALT})$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ScheduledItem:
    """One persisted home-scoped scheduled occurrence."""

    schedule_id: str
    label: str
    due_at: float
    created_at: float
    patch_id: str = ""
    delivered: bool = False
    cancelled: bool = False
    late: bool = False


def parse_duration_spec(spec: str) -> tuple[int, str] | None:
    """Parse a positive duration and label; return None for invalid or out-of-range input."""
    clean = " ".join(spec.strip().split())
    if not clean:
        return None
    match = _LEAD_RE.fullmatch(clean) or _IN_RE.fullmatch(clean)
    if match is None:
        return None
    amount = int(match.group("num"))
    seconds = amount * _UNIT_SECONDS[match.group("unit").lower()]
    if seconds <= 0 or seconds > MAX_DURATION_S:
        return None
    label = (match.group("label") or f"{amount} {match.group('unit').lower()}").strip()
    return seconds, label


class ClockScheduler:
    """Generic durable scheduler: never reads wall clock directly, fires once across restarts."""

    def __init__(self, records: RecordsService, clock: ClockPort) -> None:
        self._records = records
        self._clock = clock
        self._empty_homes: set[str] = set()

    def _ids(self, home_id: str) -> list[str]:
        raw = self._records.get_kv(home_id, CLOCK_NAMESPACE, CLOCK_INDEX_KEY)
        if raw is None:
            return []
        return [str(x) for x in json.loads(raw)]

    def _save_ids(self, home_id: str, ids: list[str]) -> None:
        self._records.put_kv(home_id, CLOCK_NAMESPACE, CLOCK_INDEX_KEY, json.dumps(ids))

    def _load(self, home_id: str, schedule_id: str) -> ScheduledItem | None:
        raw = self._records.get_kv(home_id, CLOCK_NAMESPACE, schedule_id)
        if raw is None:
            return None
        data = json.loads(raw)
        return ScheduledItem(
            schedule_id=str(data["schedule_id"]),
            label=str(data["label"]),
            due_at=float(data["due_at"]),
            created_at=float(data["created_at"]),
            patch_id=str(data.get("patch_id", "")),
            delivered=bool(data["delivered"]),
            cancelled=bool(data["cancelled"]),
            late=bool(data["late"]),
        )

    def _save(self, home_id: str, item: ScheduledItem) -> None:
        self._records.put_kv(home_id, CLOCK_NAMESPACE, item.schedule_id, json.dumps(asdict(item)))

    def current_time(self) -> str:
        """Format the current ClockPort time in UTC."""
        now_s = self._clock.now(deadline_s=1.0)
        return datetime.fromtimestamp(now_s, tz=UTC).strftime("%H:%M UTC")

    def set(self, home_id: str, spec: str, *, patch_id: str = "") -> ScheduledItem | None:
        """Validate and persist one scheduled occurrence for ``home_id``."""
        parsed = parse_duration_spec(spec)
        if parsed is None:
            return None
        seconds, label = parsed
        now_s = self._clock.now(deadline_s=1.0)
        item = ScheduledItem(
            schedule_id=f"clk-{secrets.token_hex(6)}",
            label=label,
            due_at=now_s + seconds,
            created_at=now_s,
            patch_id=patch_id,
        )
        ids = self._ids(home_id)
        self._save(home_id, item)
        ids.append(item.schedule_id)
        self._save_ids(home_id, ids)
        self._empty_homes.discard(home_id)
        return item

    def list_active(self, home_id: str) -> tuple[ScheduledItem, ...]:
        """Return all active (undelivered, uncancelled) schedules for ``home_id``."""
        if home_id in self._empty_homes:
            return ()
        active: list[ScheduledItem] = []
        for sid in self._ids(home_id):
            item = self._load(home_id, sid)
            if item is not None and not item.delivered and not item.cancelled:
                active.append(item)
        if not active:
            self._empty_homes.add(home_id)
        return tuple(sorted(active, key=lambda row: (row.due_at, row.schedule_id)))

    def cancel(self, home_id: str, query: str) -> ScheduledItem | None:
        """Cancel one matching active schedule by ID or label."""
        needle = query.strip().lower()
        if not needle:
            return None
        for item in self.list_active(home_id):
            if item.schedule_id.lower() == needle or needle in item.label.lower():
                updated = ScheduledItem(
                    schedule_id=item.schedule_id,
                    label=item.label,
                    due_at=item.due_at,
                    created_at=item.created_at,
                    patch_id=item.patch_id,
                    delivered=False,
                    cancelled=True,
                    late=False,
                )
                self._save(home_id, updated)
                return updated
        return None

    def pending_due(self, home_id: str, *, patch_id: str = "") -> tuple[ScheduledItem, ...]:
        """Return active schedules due at or before now without marking them delivered yet."""
        now_s = self._clock.now(deadline_s=1.0)
        ready: list[ScheduledItem] = []
        for item in self.list_active(home_id):
            if patch_id and item.patch_id and item.patch_id != patch_id:
                continue
            if item.due_at <= now_s:
                ready.append(
                    ScheduledItem(
                        schedule_id=item.schedule_id,
                        label=item.label,
                        due_at=item.due_at,
                        created_at=item.created_at,
                        patch_id=item.patch_id,
                        delivered=False,
                        cancelled=False,
                        late=(now_s - item.due_at) > LATE_THRESHOLD_S,
                    )
                )
        return tuple(ready)

    def mark_delivered(self, home_id: str, schedule_id: str) -> bool:
        """Persist delivered=True once delivery succeeds so it never fires twice (CLK-1)."""
        item = self._load(home_id, schedule_id)
        if item is None or item.delivered or item.cancelled:
            return False
        now_s = self._clock.now(deadline_s=1.0)
        updated = ScheduledItem(
            schedule_id=item.schedule_id,
            label=item.label,
            due_at=item.due_at,
            created_at=item.created_at,
            patch_id=item.patch_id,
            delivered=True,
            cancelled=False,
            late=(now_s - item.due_at) > LATE_THRESHOLD_S,
        )
        self._save(home_id, updated)
        return True

    def due(self, home_id: str, *, patch_id: str = "") -> tuple[ScheduledItem, ...]:
        """Mark and return every active schedule due at or before now (once only, CLK-1/2)."""
        fired: list[ScheduledItem] = []
        for item in self.pending_due(home_id, patch_id=patch_id):
            self.mark_delivered(home_id, item.schedule_id)
            fired.append(
                ScheduledItem(
                    schedule_id=item.schedule_id,
                    label=item.label,
                    due_at=item.due_at,
                    created_at=item.created_at,
                    patch_id=item.patch_id,
                    delivered=True,
                    cancelled=False,
                    late=item.late,
                )
            )
        return tuple(fired)

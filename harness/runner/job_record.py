"""The saved record of one job: what was asked, what was done and what waits (RUN-3, R2)."""

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from harness.records.service import RecordsService

JobStatus = Literal["active", "waiting", "finished"]
Ended = Literal["finished", "waiting", "limit", "failed", "busy", "reused"]
StepStatus = Literal["running", "done", "refused", "failed", "uncertain"]
JOBS, APPROVALS, PENDING, LAST, SPENT = "jobs", "approvals", "job_pending", "job_last", "job_spent"
CANCELLED = "job_cancelled"
ALL_HOMES, TOTAL = "_system", "total"


@dataclass
class Step:
    """One ability the job asked for, and what happened."""

    ability_id: str
    item_id: str
    value: str
    status: StepStatus
    detail: str = ""
    collection: str = ""
    receipt_id: str = ""
    changes: bool = False


@dataclass
class Waiting:
    """The one action a person is asked about."""

    approval_id: str
    item_id: str
    ability_id: str
    value: str
    title: str
    receiver: str
    undoable: bool
    item_digest: str
    expires_at: float
    target_digest: str = ""
    target_ref: str = ""
    presentation_schema: dict[str, str] = field(default_factory=dict[str, str])


@dataclass
class Job:
    """One saved job of one home."""

    job_id: str
    home_id: str
    patch_id: str
    patch_parts: tuple[str, ...]
    request_id: str
    language: str
    text: str
    created_at: float
    profile: str
    status: JobStatus = "active"
    ended: Ended = "finished"
    # A digest of the words asked, kept after the words are dropped.
    said: str = ""
    steps: list[Step] = field(default_factory=list[Step])
    waiting: Waiting | None = None
    after_outside_text: bool = False
    seconds: float = 0.0
    cost: float = 0.0
    claimed_by: str = ""
    claimed_membership: str = ""
    accepted_scope: str = ""


def digest_of(text: str) -> str:
    """A fixed-length name for words that must not be kept."""
    return hashlib.sha256(text.encode()).hexdigest()


def dump(job: Job) -> str:
    """Turn a job into the text that is stored."""
    return json.dumps(asdict(job), ensure_ascii=False)


def parse(raw: str) -> Job:
    """Read a stored job."""
    data: dict[str, Any] = json.loads(raw)
    waiting = data.pop("waiting")
    saved: list[dict[str, Any]] = data.pop("steps")
    steps: list[Step] = [Step(**step) for step in saved]
    parts = tuple(data.pop("patch_parts"))
    return Job(
        **data,
        patch_parts=parts,
        steps=steps,
        waiting=None if waiting is None else Waiting(**waiting),
    )


class JobStore:
    """Jobs kept in each home's own records, so they are encrypted and erased with the home."""

    def __init__(self, records: RecordsService) -> None:
        self._records = records

    def save(self, job: Job) -> None:
        """Write the whole job in one change."""
        self._records.put_kv(job.home_id, JOBS, job.job_id, dump(job))

    def load(self, home_id: str, job_id: str) -> Job | None:
        """Return one job of this home, or None."""
        raw = self._records.get_kv(home_id, JOBS, job_id)
        return None if raw is None else parse(raw)

    def waiting_ids(self, home_id: str) -> list[str]:
        """Approval ids this home has not answered yet."""
        raw = self._records.get_kv(home_id, PENDING, "ids")
        return [] if raw is None else [str(i) for i in json.loads(raw)]

    def ask(self, job: Job, approval_id: str) -> None:
        """Remember which job an approval belongs to and list it for the home."""
        self._records.put_kv(job.home_id, APPROVALS, approval_id, job.job_id)
        ids = [*self.waiting_ids(job.home_id), approval_id]
        self._records.put_kv(job.home_id, PENDING, "ids", json.dumps(ids))

    def drop(self, home_id: str, approval_id: str) -> None:
        """Take a used or expired approval off the home's list."""
        self._records.delete_kv(home_id, APPROVALS, approval_id)
        ids = [i for i in self.waiting_ids(home_id) if i != approval_id]
        self._records.put_kv(home_id, PENDING, "ids", json.dumps(ids))

    def job_of(self, home_id: str, approval_id: str) -> str | None:
        """Return the job an unanswered approval belongs to."""
        return self._records.get_kv(home_id, APPROVALS, approval_id)

    def set_last(self, home_id: str, patch_id: str, job_id: str) -> None:
        """Note the last job from this patch that changed something."""
        self._records.put_kv(home_id, LAST, patch_id, job_id)

    def last(self, home_id: str, patch_id: str) -> str:
        """Return the last job from this patch that changed something, or ""."""
        return self._records.get_kv(home_id, LAST, patch_id) or ""

    def note_cancel(self, job: Job, request_id: str) -> None:
        """Remember which request took back this job's question, in case it is sent again."""
        noted = json.dumps([request_id, job.job_id])
        self._records.put_kv(job.home_id, CANCELLED, job.patch_id, noted)

    def cancelled_by(self, home_id: str, patch_id: str, request_id: str) -> str:
        """The job whose question this patch's request already took back, or ""."""
        raw = self._records.get_kv(home_id, CANCELLED, patch_id)
        noted, job_id = ("", "") if raw is None else json.loads(raw)
        return str(job_id) if noted == request_id else ""

    def spent(self, home_id: str, day: int) -> tuple[float, float]:
        """Cost and engine seconds this home used on one day."""
        raw = self._records.get_kv(home_id, SPENT, str(day))
        if raw is None:
            return 0.0, 0.0
        cost, seconds = json.loads(raw)
        return float(cost), float(seconds)

    def reserve_day(
        self,
        home_id: str,
        day: int,
        share: tuple[float, float],
        limits: tuple[float, float],
    ) -> bool:
        """Atomically reserve day budget via CAS, returning False on conflict or exhaustion."""
        cost, seconds = share
        day_cost, day_seconds = limits
        raw = self._records.get_kv(home_id, SPENT, str(day))
        old_cost, old_seconds = (
            (0.0, 0.0) if raw is None else tuple(float(v) for v in json.loads(raw))
        )
        if old_cost + cost > day_cost or old_seconds + seconds > day_seconds:
            return False
        updated = json.dumps([old_cost + cost, old_seconds + seconds])
        return self._records.put_kv_if(home_id, SPENT, str(day), raw, updated)

    def reserve_total(self, cost: float, total_cost: float) -> bool:
        """Atomically reserve aggregate total_cost via CAS, returning False on conflict/limit."""
        raw = self._records.get_kv(ALL_HOMES, SPENT, TOTAL)
        old_total = 0.0 if raw is None else float(json.loads(raw))
        if old_total + cost > total_cost:
            return False
        updated = json.dumps(old_total + cost)
        return self._records.put_kv_if(ALL_HOMES, SPENT, TOTAL, raw, updated)

    def add_day_spent(self, home_id: str, day: int, cost: float, seconds: float) -> None:
        """Atomically adjust what this home used on one day."""
        while True:
            raw = self._records.get_kv(home_id, SPENT, str(day))
            old_cost, old_seconds = (
                (0.0, 0.0) if raw is None else tuple(float(v) for v in json.loads(raw))
            )
            total = json.dumps([old_cost + cost, old_seconds + seconds])
            if self._records.put_kv_if(home_id, SPENT, str(day), raw, total):
                return

    def add_spent(self, home_id: str, day: int, cost: float, seconds: float) -> None:
        """Atomically add to what this home used on one day and the all-homes total."""
        self.add_day_spent(home_id, day, cost, seconds)
        while True:
            raw = self._records.get_kv(ALL_HOMES, SPENT, TOTAL)
            old_total = 0.0 if raw is None else float(json.loads(raw))
            if self._records.put_kv_if(ALL_HOMES, SPENT, TOTAL, raw, json.dumps(old_total + cost)):
                return

    def total_cost(self) -> float:
        """What every home together has cost so far."""
        raw = self._records.get_kv(ALL_HOMES, SPENT, TOTAL)
        return 0.0 if raw is None else float(json.loads(raw))

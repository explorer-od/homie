"""The saved record of one job: what was asked, what was done and what waits (RUN-3, R2)."""

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from harness.records.service import RecordsService

JobStatus = Literal["active", "waiting", "finished"]
StepStatus = Literal["running", "done", "refused", "failed", "uncertain"]
JOBS, APPROVALS, PENDING, LAST, SPENT = "jobs", "approvals", "job_pending", "job_last", "job_spent"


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
    steps: list[Step] = field(default_factory=list[Step])
    waiting: Waiting | None = None
    after_outside_text: bool = False
    seconds: float = 0.0
    cost: float = 0.0


def dump(job: Job) -> str:
    """Turn a job into the text that is stored."""
    raise NotImplementedError


def parse(raw: str) -> Job:
    """Read a stored job."""
    raise NotImplementedError


class JobStore:
    """Jobs kept in each home's own records, so they are encrypted and erased with the home."""

    def __init__(self, records: RecordsService) -> None:
        raise NotImplementedError

    def save(self, job: Job) -> None:
        """Write the whole job in one change."""
        raise NotImplementedError

    def load(self, home_id: str, job_id: str) -> Job | None:
        """Return one job of this home, or None."""
        raise NotImplementedError

    def waiting_ids(self, home_id: str) -> list[str]:
        """Approval ids this home has not answered yet."""
        raise NotImplementedError

    def ask(self, job: Job, approval_id: str) -> None:
        """Remember which job an approval belongs to and list it for the home."""
        raise NotImplementedError

    def take(self, home_id: str, approval_id: str) -> str | None:
        """Use an approval request once; return its job id, or None if already used."""
        raise NotImplementedError

    def job_of(self, home_id: str, approval_id: str) -> str | None:
        """Return the job an unanswered approval belongs to."""
        raise NotImplementedError

    def set_last(self, home_id: str, patch_id: str, job_id: str) -> None:
        """Note the last job from this patch that changed something."""
        raise NotImplementedError

    def last(self, home_id: str, patch_id: str) -> str:
        """Return the last job from this patch that changed something, or ""."""
        raise NotImplementedError

    def spent(self, home_id: str, day: int) -> tuple[float, float]:
        """Cost and engine seconds this home used on one day."""
        raise NotImplementedError

    def add_spent(self, home_id: str, day: int, cost: float, seconds: float) -> None:
        """Add to what this home used on one day."""
        raise NotImplementedError

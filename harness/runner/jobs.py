"""Run a job: the engine chooses, and Homie checks, runs and records every step (RUN-1..4)."""

import secrets
import threading
from dataclasses import replace
from typing import Literal

from contracts.generated.homie_approval_1 import Approval
from harness.gate.gate import ApprovalGrant, GateRequest, compute_payload_digest
from harness.ports.engine import BurstResult, Goal, Offer, Outcome, PastStep
from harness.ports.errors import PortError
from harness.runner.job_record import Job, JobStore, Step, Waiting
from harness.runner.job_types import (
    Choice,
    Ended,
    JobConfig,
    JobOutcome,
    JobParts,
    JobRequest,
    choices,
)
from harness.runner.job_undo import undo_job
from harness.runner.runner import RunInput, RunResult

DAY_S = 86400
MAX_DETAIL = 1000
MAX_VALUE = 1500


class Jobs:
    """Saved jobs for many homes. The engine can act only through ``_perform``."""

    def __init__(self, parts: JobParts, config: JobConfig | None = None) -> None:
        raise NotImplementedError

    def _lock(self, home_id: str) -> threading.RLock:
        """One lock for each home, so jobs that change the same home take turns."""
        raise NotImplementedError

    def _now(self) -> float:
        raise NotImplementedError

    def start(self, request: JobRequest) -> JobOutcome:
        """Start a job for the home, or return where the same request already stands."""
        raise NotImplementedError

    def _over_limit(self, job: Job) -> bool:
        raise NotImplementedError

    def _work(self, job: Job) -> JobOutcome:
        """One burst of the engine, then save what it cost and where the job stands."""
        raise NotImplementedError

    def _spend(self, job: Job, result: BurstResult, seconds: float) -> None:
        raise NotImplementedError

    def _end(self, job: Job, status: Ended, text: str) -> JobOutcome:
        """Close the job, keeping only receipts and what happened, not the words."""
        raise NotImplementedError

    def _outcome(self, job: Job, status: Ended, text: str = "") -> JobOutcome:
        raise NotImplementedError

    def _perform(self, job: Job, ability_id: str, value: str) -> Outcome:
        """Carry out one thing the engine asked for, if the gate allows it."""
        raise NotImplementedError

    def _request(self, job: Job, choice: Choice, value: str, approval_id: str) -> GateRequest:
        raise NotImplementedError

    def _decide(
        self,
        job: Job,
        choice: Choice,
        value: str,
        *,
        approval_id: str,
        earlier: Step | None,
    ) -> Outcome:
        raise NotImplementedError

    def _record(self, job: Job, step: Step, result: RunResult, *, outside: bool) -> None:
        raise NotImplementedError

    def _ask(self, job: Job, choice: Choice, value: str) -> None:
        raise NotImplementedError

    def pending(self, home_id: str) -> list[Approval]:
        """What this home's approvers are asked, written by the harness, never by the model."""
        raise NotImplementedError

    def answer(self, home_id: str, approval_id: str, *, yes: bool) -> JobOutcome | None:
        """Use a person's answer once. None if there is nothing waiting for it."""
        raise NotImplementedError

    def _carry_out(self, job: Job, waiting: Waiting, *, yes: bool) -> None:
        """Run exactly what was shown, or record that it was not allowed."""
        raise NotImplementedError

    def last_change(self, home_id: str, patch_id: str) -> str:
        """The last job from this patch that changed something, or ""."""
        raise NotImplementedError

    def undo(self, home_id: str, job_id: str) -> tuple[int, list[str]]:
        """Take back every change of a job that can be; name the abilities that can't."""
        raise NotImplementedError


def _told(status: str) -> Literal["done", "refused", "failed", "uncertain"]:
    """How a stored step is told to the engine; a step still running is not known."""
    raise NotImplementedError

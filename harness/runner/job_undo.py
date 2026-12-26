"""Take back everything a job changed (R10): each change gets its own gate decision."""

from harness.gate.gate import GateRequest, compute_payload_digest
from harness.runner.job_record import Job, Step
from harness.runner.job_types import JobParts, choices
from harness.runner.runner import RunInput


def undo_job(job: Job, parts: JobParts, now_s: float) -> tuple[int, list[str]]:
    """Return how many changes were taken back and the abilities whose changes stay."""
    raise NotImplementedError


def _undo_step(job: Job, step: Step, parts: JobParts, now_s: float) -> bool:
    raise NotImplementedError

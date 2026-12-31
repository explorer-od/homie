"""Take back a question that waits for a yes, from the room that asked it (015 R5)."""

from collections.abc import Callable

from harness.runner.job_record import Job, JobStore, Waiting
from harness.runner.job_types import JobOutcome


def cancel_question(
    store: JobStore,
    job: Job | None,
    request_id: str,
    now_s: float,
    close: Callable[[Job, Waiting, str], JobOutcome],
) -> JobOutcome | None:
    """Not implemented."""
    raise NotImplementedError

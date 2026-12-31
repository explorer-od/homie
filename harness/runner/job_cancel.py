"""Take back a question that waits for a yes, from the room that asked it (015 R5)."""

from collections.abc import Callable

from harness.runner.job_asking import job_outcome
from harness.runner.job_record import Job, JobStore, Waiting
from harness.runner.job_types import JobOutcome


def job_to_cancel(store: JobStore, home_id: str, patch_id: str, request_id: str) -> str:
    """The job this request already cancelled, else the patch's newest open question, else ""."""
    listed = (store.job_of(home_id, asked) or "" for asked in reversed(store.waiting_ids(home_id)))
    jobs = (store.load(home_id, job_id) for job_id in listed)
    open_here = (j.job_id for j in jobs if j and j.patch_id == patch_id and not j.claimed_by)
    newest = next(open_here, "")
    # Read last: a repeat that no longer sees its question in the list then finds this note.
    return store.cancelled_by(home_id, patch_id, request_id) or newest


def cancel_question(
    store: JobStore,
    job: Job | None,
    request_id: str,
    now_s: float,
    close: Callable[[Job, Waiting, str], JobOutcome],
) -> JobOutcome | None:
    """Close the question if it is still open, or say again that this request closed it."""
    if job is None:
        return None
    if job.waiting is None:
        repeated = store.cancelled_by(job.home_id, job.patch_id, request_id) == job.job_id
        return job_outcome(job, job.ended) if repeated else None
    if job.claimed_by or job.waiting.expires_at <= now_s:
        return None
    store.note_cancel(job, request_id)
    return close(job, job.waiting, "cancelled")

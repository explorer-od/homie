"""What a home may still spend on the engine, counting the bursts still running (RUN-2, R12)."""

import threading
from dataclasses import dataclass

from harness.runner.job_record import Job, JobStore
from harness.runner.job_types import JobConfig


@dataclass(frozen=True)
class Hold:
    """What one burst may use, set aside until its real use is recorded."""

    cost: float
    seconds: float


class Budget:
    """Sets each burst's share aside, so two jobs never get the same balance."""

    def __init__(self, store: JobStore, config: JobConfig) -> None:
        self._store = store
        self._config = config
        self._held: dict[str, list[Hold]] = {}
        self._lock = threading.Lock()

    def reserve(self, job: Job, day: int) -> Hold | None:
        """Return the share for the job's next burst, or None at a limit."""
        limits = self._config
        with self._lock:
            held = self._held.setdefault(job.home_id, [])
            cost, seconds = self._store.spent(job.home_id, day)
            left_cost = min(
                limits.job_cost - job.cost,
                limits.day_cost - cost - sum(h.cost for h in held),
            )
            left_seconds = min(
                limits.job_seconds - job.seconds,
                limits.day_seconds - seconds - sum(h.seconds for h in held),
            )
            if left_cost <= 0 or left_seconds <= 0:
                return None
            hold = Hold(left_cost, min(left_seconds, limits.burst_deadline_s))
            held.append(hold)
            return hold

    def release(self, home_id: str, hold: Hold) -> None:
        """Give the share back once the real use is written down."""
        with self._lock:
            self._held[home_id].remove(hold)

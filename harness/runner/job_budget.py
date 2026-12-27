"""What a home may still spend on the engine, counting the bursts still running (RUN-2, R12)."""

import threading
from dataclasses import dataclass

from harness.runner.job_record import Job, JobStore
from harness.runner.job_types import JobConfig


@dataclass(frozen=True)
class Hold:
    """What one burst was charged before it ran."""

    day: int
    cost: float
    seconds: float


class Budget:
    """Charges each burst's share before it runs and corrects it afterwards.

    The charge is stored, so a restart during a burst leaves it paid for, never free.
    """

    def __init__(self, store: JobStore, config: JobConfig) -> None:
        self._store = store
        self._config = config
        self._lock = threading.Lock()

    def reserve(self, job: Job, day: int) -> Hold | None:
        """Charge and return the share for the job's next burst, or None at a limit."""
        limits = self._config
        with self._lock:
            while True:
                cost, seconds = self._store.spent(job.home_id, day)
                left_cost = min(
                    limits.job_cost - job.cost,
                    limits.day_cost - cost,
                    limits.total_cost - self._store.total_cost(),
                )
                left_seconds = min(limits.job_seconds - job.seconds, limits.day_seconds - seconds)
                if left_cost <= 0 or left_seconds <= 0:
                    return None
                hold = Hold(day, left_cost, min(left_seconds, limits.burst_deadline_s))
                job.cost += hold.cost
                self._store.save(job)
                if self._store.reserve_day(
                    job.home_id,
                    day,
                    (hold.cost, hold.seconds),
                    (limits.day_cost, limits.day_seconds),
                ):
                    if self._store.reserve_total(hold.cost, limits.total_cost):
                        return hold
                    self._store.add_day_spent(job.home_id, day, -hold.cost, -hold.seconds)
                job.cost -= hold.cost
                self._store.save(job)

    def settle(self, job: Job, hold: Hold, cost: float, seconds: float) -> None:
        """Replace the charged share with what the burst really used."""
        with self._lock:
            job.cost += cost - hold.cost
            job.seconds += seconds
            self._store.add_spent(job.home_id, hold.day, cost - hold.cost, seconds - hold.seconds)

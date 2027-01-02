"""What a home may still spend on the engine, counting the bursts still running (RUN-2, R12)."""

import threading
from collections.abc import Callable
from dataclasses import dataclass

from harness.ports.engine import Allowance, BurstResult, Goal, Offer, Outcome, PastStep
from harness.ports.errors import PortError
from harness.runner import job_log
from harness.runner.job_asking import told
from harness.runner.job_memory import memory_supplier
from harness.runner.job_record import Job, JobStore
from harness.runner.job_types import JobConfig, JobParts, choices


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
        self.config = config
        self._lock = threading.Lock()

    def reserve(self, job: Job, day: int) -> Hold | None:
        """Charge and return the share for the job's next burst, or None at a limit."""
        limits = self.config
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


def run_burst(
    parts: JobParts,
    budget: Budget,
    job: Job,
    hold: Hold,
    *,
    perform: Callable[[str, str], Outcome],
) -> BurstResult | None:
    """Run one burst and settle what it used, however it ends; None if the engine broke."""
    config = budget.config
    offers = tuple(
        Offer(ability_id, choice.ability.description or ability_id)
        for ability_id, choice in sorted(choices(parts.registry, job).items())
        if choice.ability.action != "collection.undo"
    )
    past = tuple(
        PastStep(s.ability_id, s.value, Outcome(told(s.status), s.detail)) for s in job.steps
    )
    allowance = Allowance(hold.cost, config.price_in_per_million, config.price_out_per_million)
    goal = Goal(
        job.text,
        job.language,
        offers,
        past,
        allowance,
        memory_for_call=memory_supplier(parts, job),
    )
    started = parts.clock.now(deadline_s=1.0)
    used, error = BurstResult("limit"), ""
    try:
        used = parts.engine.burst(
            goal, perform, max_rounds=config.max_rounds, deadline_s=hold.seconds
        )
    except Exception as exc:
        error = type(exc).__name__
        if not isinstance(exc, PortError):
            raise
        used = BurstResult("limit", "", 0, exc.input_tokens, exc.output_tokens, exc.usage_unknown)
        return None
    finally:
        measured = (
            used.input_tokens * config.price_in_per_million
            + used.output_tokens * config.price_out_per_million
        ) / 1_000_000
        cost = max(hold.cost, measured) if used.usage_unknown else measured
        seconds = parts.clock.now(deadline_s=1.0) - started
        budget.settle(job, hold, cost, seconds)
        parts.log(job_log.burst_ended(job, used, cost, seconds, error))
    return used

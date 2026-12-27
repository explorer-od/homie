"""What a job tells the log: each step and whose request it is, without a word anyone said.

An ability the engine asked for by a name the home doesn't have is told without that name,
because the engine may have made it out of what was said.
"""

from harness.gate.gate import GateDecision
from harness.ports.engine import BurstResult
from harness.ports.log import Value
from harness.runner.job_record import Job, Step, Waiting
from harness.runner.job_types import Choice, JobFact
from harness.runner.runner import RunInput, RunResult, receipt_for


def _fact(job: Job, event: str, request_id: str, **fields: Value) -> JobFact:
    """A fact under the request that asked for the job, or under the one that undoes it."""
    receipt = receipt_for(job.home_id, job.patch_id, request_id or job.request_id)
    return JobFact(receipt, event, fields)


def decided(job: Job, decision: GateDecision, request_id: str = "") -> JobFact:
    """The gate's yes, no or ask, and its reason."""
    return _fact(
        job,
        "gate.decided",
        request_id,
        verdict=decision.verdict,
        reason=decision.reason,
        item=decision.item_id,
        ability=decision.ability_id,
    )


def ran(job: Job, ability_id: str, asked: RunInput, result: RunResult, by: str = "") -> JobFact:
    """How an ability ended, and whether anything was saved."""
    own = receipt_for(asked.home_id, asked.patch_id, asked.request_id)
    return _fact(
        job,
        "ability.ended",
        by,
        item=asked.item_id,
        ability=ability_id,
        status=result.status,
        reason=result.reason,
        error=result.error,
        saved=result.saved,
        repeat=result.repeats(own) or "",
    )


def not_run(
    job: Job, step: Choice | Step | Waiting | None, reason: str, request_id: str = ""
) -> JobFact:
    """A step that was not taken, and why; one cut off by a restart may have happened."""
    cut_off = reason == "cut_off"
    if isinstance(step, Choice):
        item, ability = step.item.id, step.ability.id
    else:
        item, ability = (step.item_id, step.ability_id) if step else ("", "")
    return _fact(
        job,
        "ability.ended",
        request_id,
        item=item,
        ability=ability,
        status="uncertain" if cut_off else "refused",
        reason=reason,
        saved="unknown" if cut_off else "no",
    )


def burst_ended(job: Job, used: BurstResult, cost: float, seconds: float, error: str) -> JobFact:
    """How one turn at the engine ended, what it used, and the name of what broke it."""
    return _fact(
        job,
        "engine.ended",
        "",
        status="failed" if error else used.status,
        error=error,
        rounds=used.rounds,
        tokens_in=used.input_tokens,
        tokens_out=used.output_tokens,
        cost=round(float(cost), 4),
        ms=round(1000 * seconds),
        profile=job.profile,
    )


def no_budget(job: Job) -> JobFact:
    """The engine was not asked, because a limit is used up."""
    return _fact(job, "engine.ended", "", status="refused", reason="no_budget")

"""Take back everything a job changed (R10): each change gets its own gate decision."""

from harness.gate.gate import GateRequest, compute_payload_digest
from harness.runner.job_log import decided, not_run, ran
from harness.runner.job_record import Job, Step
from harness.runner.job_types import JobParts, choices
from harness.runner.runner import RunInput, receipt_for


def undo_job(job: Job, parts: JobParts, now_s: float, request_id: str) -> tuple[int, list[str]]:
    """Return how many changes were taken back and the abilities whose changes stay."""
    undone = 0
    kept: list[str] = []
    for step in job.steps:
        if not step.changes or step.status not in ("done", "uncertain", "running"):
            continue
        if not step.receipt_id and step.status != "done":
            # No reply was kept: an addition's receipt follows from the job and the step.
            said = f"{job.job_id}:{job.steps.index(step)}"
            step.receipt_id = receipt_for(job.home_id, job.patch_id, said)
        if _undo_step(job, step, parts, now_s, request_id):
            undone += 1
            step.receipt_id = ""
            step.changes = False
        else:
            kept.append(step.ability_id)
    return undone, kept


def _undo_step(job: Job, step: Step, parts: JobParts, now_s: float, request_id: str) -> bool:
    found = next(
        (
            c
            for c in choices(parts.registry, job).values()
            if c.item.id == step.item_id
            and c.ability.action == "collection.undo"
            and c.ability.collection == step.collection
        ),
        None,
    )
    if found is None or not step.receipt_id:
        parts.log(not_run(job, step, "no_undo", request_id))
        return False
    digest = compute_payload_digest(found.item.id, found.ability.id, "", step.receipt_id)
    decision = parts.gate.decide(
        GateRequest(
            home_id=job.home_id,
            patch_parts=job.patch_parts,
            item_id=found.item.id,
            ability_id=found.ability.id,
            payload_digest=digest,
            now_s=now_s,
            private=False,
            after_outside_text=False,
        )
    )
    parts.log(decided(job, decision, request_id))
    asked = RunInput(
        home_id=job.home_id,
        item_id=found.item.id,
        request_id=f"{job.job_id}:undo:{job.steps.index(step)}",
        payload_digest=digest,
        target_receipt_id=step.receipt_id,
        patch_id=job.patch_id,
    )
    result = parts.runner.run(decision, found.ability, asked)
    parts.log(ran(job, found.ability.id, asked, result, request_id))
    return result.status == "done"

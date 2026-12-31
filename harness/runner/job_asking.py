"""The words and records around asking a person, all written by the harness (RUN-1, R7)."""

from dataclasses import dataclass, replace
from typing import Literal

from contracts.generated.homie_approval_1 import Approval
from harness.gate.gate import ApprovalGrant, GateRequest, compute_payload_digest
from harness.gate.wider import Length
from harness.runner.job_record import Ended, Job, Step, Waiting
from harness.runner.job_types import Choice, JobOutcome
from harness.runner.runner import RunResult

MAX_DETAIL = 1000

# Why a step a person was asked about was not taken, as the job's record says it.
WHY = {
    "expired": "expired",
    "declined": "the person said no",
    "cancelled": "it was cancelled where it was asked",
    "changed_item": "it changed or was switched off",
    "removed_patch": "the patch was removed",
}


@dataclass(frozen=True)
class GateScope:
    """Approval id and shared-patch flag for one gate request."""

    approval_id: str = ""
    patch_shared: bool = True


def gate_request(
    job: Job,
    choice: Choice,
    value: str,
    now_s: float,
    scope: GateScope | None = None,
) -> GateRequest:
    """What the gate is told about one step of a job."""
    resolved = scope or GateScope()
    return GateRequest(
        home_id=job.home_id,
        patch_parts=job.patch_parts,
        item_id=choice.item.id,
        ability_id=choice.ability.id,
        payload_digest=compute_payload_digest(choice.item.id, choice.ability.id, value),
        now_s=now_s,
        private=choice.ability.about == "person",
        patch_shared=resolved.patch_shared,
        after_outside_text=job.after_outside_text,
        approval_id=resolved.approval_id,
        receiver=choice.ability.receiver or "home",
        # Homie can take back only its own list changes, whatever a tool claims.
        homie_can_undo=choice.ability.action != "tool.call",
    )


def waiting_for(
    choice: Choice,
    value: str,
    *,
    approval_id: str,
    digests: tuple[str, str],
    expires_at: float,
) -> Waiting:
    """What the job waits for: exactly this ability with exactly this value."""
    item_digest, target_digest = digests
    return Waiting(
        approval_id=approval_id,
        item_id=choice.item.id,
        ability_id=choice.ability.id,
        value=value,
        title=f"{choice.item.title}: {choice.ability.id}"[:200],
        receiver=choice.ability.receiver,
        # Homie can take back only its own list changes, whatever a tool claims.
        undoable=choice.ability.action != "tool.call" and choice.ability.undo == "yes",
        item_digest=item_digest,
        expires_at=expires_at,
        target_digest=target_digest,
    )


def approval_for(job: Job, waiting: Waiting, *, offers: tuple[Length, ...] = ("once",)) -> Approval:
    """What the home's approver is shown."""
    return Approval(
        format="homie.approval/1",
        approval_id=waiting.approval_id,
        job_id=job.job_id,
        title=waiting.title,
        receiver=waiting.receiver,
        details=waiting.value or "(no details)",
        undoable=waiting.undoable,
        expires_at=int(waiting.expires_at),
        offers=list(offers),
    )


@dataclass(frozen=True)
class CarryChecks:
    """Live checks verified before executing an approved waiting step."""

    yes: bool
    present: bool
    choice: Choice | None
    item_ok: bool
    target_ok: bool


def refusal_reason(waiting: Waiting, checks: CarryChecks, now_s: float) -> str:
    """Return why a waiting step may not run, or '' when it may proceed."""
    expired = waiting.expires_at <= now_s
    changed = (not checks.item_ok) or (not checks.target_ok)
    if not (not checks.yes or expired or checks.choice is None or changed):
        return ""
    reason = "expired" if expired else "declined"
    reason = "changed_item" if checks.choice is None or changed else reason
    return reason if checks.present else "removed_patch"


def approval_grant_for(job: Job, waiting: Waiting, choice: Choice) -> ApprovalGrant:
    """Build the single-use ApprovalGrant for a confirmed waiting step."""
    return ApprovalGrant(
        home_id=job.home_id,
        item_id=waiting.item_id,
        ability_id=waiting.ability_id,
        receiver=choice.ability.receiver or "home",
        payload_digest=compute_payload_digest(waiting.item_id, waiting.ability_id, waiting.value),
        expires_at=waiting.expires_at,
    )


def not_allowed(waiting: Waiting, reason: str) -> Step:
    """The record of a step a person was asked about that was not taken."""
    return Step(waiting.ability_id, waiting.item_id, waiting.value, "refused", WHY[reason])


def told(status: str) -> Literal["done", "refused", "failed", "uncertain"]:
    """How a stored step is told to the engine; a step still running is not known."""
    known: dict[str, Literal["done", "refused", "failed"]] = {
        "done": "done",
        "refused": "refused",
        "failed": "failed",
    }
    return known.get(status, "uncertain")


def record_step(job: Job, step: Step, result: RunResult, *, outside: bool) -> None:
    """Write the outcome of a single runner execution onto ``step`` and ``job``."""
    step.status = result.status
    step.detail = "; ".join(result.lines)[:MAX_DETAIL] if result.lines else result.reason
    step.receipt_id = result.receipt_id if result.added else ""
    if step.changes and step.status == "done" and not outside:
        step.changes = result.added
    if outside:
        job.after_outside_text = True


def job_outcome(job: Job, status: Ended, text: str = "") -> JobOutcome:
    """Build the public JobOutcome snapshot for ``job``."""
    return JobOutcome(
        status=status,
        job_id=job.job_id,
        text=text,
        steps=tuple(replace(step) for step in job.steps),
        approval_id=job.waiting.approval_id if job.waiting else "",
        request_id=job.request_id,
        language=job.language,
        patch_id=job.patch_id,
        claimed_by=job.claimed_by,
    )


def clear_finished(job: Job, status: Ended) -> None:
    """Drop caller text and waiting state when closing a job."""
    job.status, job.ended = "finished", status
    job.text = ""
    job.waiting = None
    job.steps = [replace(step, value="", detail="") for step in job.steps]

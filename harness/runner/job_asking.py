"""The words and records around asking a person, all written by the harness (RUN-1, R7)."""

from typing import Literal

from contracts.generated.homie_approval_1 import Approval
from harness.gate.gate import GateRequest, compute_payload_digest
from harness.runner.job_record import Job, Step, Waiting
from harness.runner.job_types import Choice

# Why a step a person was asked about was not taken, as the job's record says it.
WHY = {
    "expired": "expired",
    "declined": "the person said no",
    "changed_item": "it changed or was switched off",
    "removed_patch": "the patch was removed",
}


def gate_request(
    job: Job, choice: Choice, value: str, approval_id: str, now_s: float
) -> GateRequest:
    """What the gate is told about one step of a job."""
    return GateRequest(
        home_id=job.home_id,
        patch_parts=job.patch_parts,
        item_id=choice.item.id,
        ability_id=choice.ability.id,
        payload_digest=compute_payload_digest(choice.item.id, choice.ability.id, value),
        now_s=now_s,
        private=choice.ability.about == "person",
        after_outside_text=job.after_outside_text,
        approval_id=approval_id,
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


def approval_for(job: Job, waiting: Waiting) -> Approval:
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

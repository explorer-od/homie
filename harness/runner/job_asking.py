"""The words and records around asking a person, all written by the harness (RUN-1, R7)."""

from typing import Literal

from contracts.generated.homie_approval_1 import Approval
from harness.runner.job_record import Job, Waiting
from harness.runner.job_types import Choice


def waiting_for(
    choice: Choice, value: str, *, approval_id: str, item_digest: str, expires_at: float
) -> Waiting:
    """What the job waits for: exactly this ability with exactly this value."""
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


def told(status: str) -> Literal["done", "refused", "failed", "uncertain"]:
    """How a stored step is told to the engine; a step still running is not known."""
    known: dict[str, Literal["done", "refused", "failed"]] = {
        "done": "done",
        "refused": "refused",
        "failed": "failed",
    }
    return known.get(status, "uncertain")

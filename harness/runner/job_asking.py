"""The words and records around asking a person, all written by the harness (RUN-1, R7)."""

import json
import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Literal, cast

from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_item_1 import ItemAbilitiesItem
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
    "missing_fact": "its details did not match what the action requires",
    "removed_patch": "the patch was removed",
}


@dataclass(frozen=True)
class GateScope:
    """Approval id, shared-patch flag, and optional bound entry target for one gate request."""

    approval_id: str = ""
    patch_shared: bool = True
    target_ref: str = ""


def _homie_can_undo(ability: ItemAbilitiesItem) -> bool:
    """Only collection.add is genuinely undoable by Homie, regardless of manifest claims."""
    return ability.action == "collection.add" and ability.undo == "yes"


def gate_request(
    job: Job,
    choice: Choice,
    value: str,
    now_s: float,
    scope: GateScope | None = None,
) -> GateRequest:
    """What the gate is told about one step of a job."""
    resolved = scope or GateScope()
    digest = compute_payload_digest(choice.item.id, choice.ability.id, value, resolved.target_ref)
    return GateRequest(
        home_id=job.home_id,
        patch_parts=job.patch_parts,
        item_id=choice.item.id,
        ability_id=choice.ability.id,
        payload_digest=digest,
        now_s=now_s,
        private=choice.ability.about == "person",
        patch_shared=resolved.patch_shared,
        after_outside_text=job.after_outside_text,
        approval_id=resolved.approval_id,
        receiver=choice.ability.receiver or "home",
        # Derive undoability from what Homie actually implements, never trusting manifest claims.
        homie_can_undo=_homie_can_undo(choice.ability),
    )


def waiting_for(
    choice: Choice,
    value: str,
    *,
    approval_id: str,
    digests: tuple[str, str, str],
    expires_at: float,
) -> Waiting:
    """What the job waits for: exactly this ability with exactly this value."""
    item_digest, target_digest, target_ref = digests
    col = choice.ability.collection
    if choice.ability.action == "collection.clear":
        title = f"Clear all items in {col} list (including any added before approval)"
    elif choice.ability.action == "collection.remove":
        title = f"Remove {value} from {col} list"
    elif choice.ability.action == "collection.update":
        title = f"Update {value} on {col} list"
    else:
        title = f"{choice.item.title}: {choice.ability.id}"
    return Waiting(
        approval_id=approval_id,
        item_id=choice.item.id,
        ability_id=choice.ability.id,
        value=value,
        title=title[:200],
        receiver=choice.ability.receiver,
        # Derive undoability from what Homie actually implements, never trusting manifest claims.
        undoable=_homie_can_undo(choice.ability),
        item_digest=item_digest,
        expires_at=expires_at,
        target_digest=target_digest,
        target_ref=target_ref,
        presentation_schema=_validated_presentation_schema(choice.ability),
    )


_SCHEMA_TYPES = frozenset({"string", "number", "boolean", "array", "object"})


def _validated_presentation_schema(ability: ItemAbilitiesItem) -> dict[str, str]:
    """Extract only valid typed field declarations from a trusted ability manifest."""
    extra = cast("dict[str, object]", ability.model_extra or {})
    raw: object = extra.get("presentation_schema")
    if not isinstance(raw, dict):
        return {}
    return {
        k.strip(): v
        for k, v in cast("dict[object, object]", raw).items()
        if isinstance(k, str) and k.strip() and isinstance(v, str) and v in _SCHEMA_TYPES
    }


def approval_for(job: Job, waiting: Waiting, *, offers: tuple[Length, ...] = ("once",)) -> Approval:
    """What the home's approver is shown."""
    body: dict[str, object] = {
        "format": "homie.approval/1",
        "approval_id": waiting.approval_id,
        "job_id": job.job_id,
        "title": waiting.title,
        "receiver": waiting.receiver,
        "details": waiting.value or "(no details)",
        "undoable": waiting.undoable,
        "expires_at": int(waiting.expires_at),
        "offers": list(offers),
    }
    if waiting.presentation_schema:
        body["presentation_schema"] = dict(waiting.presentation_schema)
    return Approval.model_validate(body)


@dataclass(frozen=True)
class CarryChecks:
    """Live checks verified before executing an approved waiting step."""

    yes: bool
    present: bool
    choice: Choice | None
    item_ok: bool
    target_ok: bool


def _is_finite_number(val: object) -> bool:
    if not isinstance(val, (int, float)) or isinstance(val, bool):
        return False
    try:
        return math.isfinite(val)
    except OverflowError:
        return False


def _matches_type(val: object, expected: str) -> bool:
    if expected == "string":
        return isinstance(val, str) and bool(val.strip())
    if expected == "number":
        return _is_finite_number(val)
    if expected == "boolean":
        return isinstance(val, bool)
    if expected == "array":
        return isinstance(val, list)
    return isinstance(val, dict)


def value_matches_schema(value: str, schema: Mapping[str, str]) -> bool:
    """Return whether ``value`` satisfies every typed field in ``schema`` (empty schema passes)."""
    if not schema:
        return True
    try:
        parsed: object = json.loads(value)
    except ValueError:
        return False
    if not isinstance(parsed, dict):
        return False
    obj = cast("dict[str, object]", parsed)
    return all(k in obj and _matches_type(obj[k], typ) for k, typ in schema.items())


def ability_value_matches_schema(ability: ItemAbilitiesItem, value: str) -> bool:
    """Validate ``value`` against ``ability``'s server-validated presentation_schema."""
    return value_matches_schema(value, _validated_presentation_schema(ability))


def unfit_value_reason(ability: ItemAbilitiesItem, value: str, max_entry: int) -> tuple[str, str]:
    """Return ``(reason, detail)`` when ``value`` is unfit for ``ability``, or ``('', '')``."""
    if ability.action == "collection.add" and not (value.strip() and len(value) <= max_entry):
        return "not_an_entry", "not a list entry"
    if not ability_value_matches_schema(ability, value):
        return "missing_fact", WHY["missing_fact"]
    return "", ""


def refusal_reason(waiting: Waiting, checks: CarryChecks, now_s: float) -> str:
    """Return why a waiting step may not run, or '' when it may proceed."""
    expired = waiting.expires_at <= now_s
    changed = (not checks.item_ok) or (not checks.target_ok)
    bad_schema = not value_matches_schema(waiting.value, waiting.presentation_schema)
    if not (not checks.yes or expired or checks.choice is None or changed or bad_schema):
        return ""
    reason = "expired" if expired else "declined"
    reason = "missing_fact" if bad_schema else reason
    reason = "changed_item" if checks.choice is None or changed else reason
    return reason if checks.present else "removed_patch"


def approval_grant_for(job: Job, waiting: Waiting, choice: Choice) -> ApprovalGrant:
    """Build the single-use ApprovalGrant for a confirmed waiting step."""
    digest = compute_payload_digest(
        waiting.item_id, waiting.ability_id, waiting.value, waiting.target_ref
    )
    return ApprovalGrant(
        home_id=job.home_id,
        item_id=waiting.item_id,
        ability_id=waiting.ability_id,
        receiver=choice.ability.receiver or "home",
        payload_digest=digest,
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
        step.changes = result.saved == "yes"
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

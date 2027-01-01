"""Durable wider yeses and atomic claiming checks for jobs (006 T05, RUN-3)."""

import json
from typing import Literal

from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_grant_1 import Grant
from harness.gate.wider import Answer, AskedFrom, Length, PatchOwners, may_answer, may_widen
from harness.records.service import RecordsService
from harness.runner.job_asking import GateScope, approval_for, gate_request
from harness.runner.job_record import Job, JobStore, Waiting
from harness.runner.job_types import Choice, JobParts, choices

GRANTS, GRANT_INDEX = "grants", "grant_index"
ClaimStatus = Literal["claimed", "already_yours", "taken", "not_allowed", "not_found"]


def effective_owners(owners: PatchOwners | None, claimed_by: str) -> PatchOwners | None:
    """A claimed job belongs only to the person who claimed it (R8)."""
    if claimed_by:
        admin = owners.admin if owners is not None else ""
        return PatchOwners(personal=True, people=(claimed_by,), admin=admin)
    return owners


def can_claim_job(person: str, owners: PatchOwners | None) -> bool:
    """Only an eligible member or admin of a shared patch may claim its job (R8)."""
    return bool(person) and (owners is None or (not owners.personal and may_answer(person, owners)))


def _claim_matches(job: Job, person: str, membership: str, owners: PatchOwners | None) -> bool:
    """Whether ``person`` + ``membership`` still hold the live claim on ``job``."""
    same_person = person == job.claimed_by
    same_mem = not job.claimed_membership or membership == job.claimed_membership
    still_eligible = owners is None or may_answer(person, owners)
    return same_person and same_mem and still_eligible


def can_see_job(person: str, job: Job, owners: PatchOwners | None, *, membership: str = "") -> bool:
    """A claimed job is visible only to its still-eligible claimant; unclaimed to approvers."""
    if not person:
        return True
    if job.claimed_by:
        return _claim_matches(job, person, membership, owners)
    return owners is None or may_answer(person, owners)


def can_stop_grant(person: str, grant: Grant, owners: PatchOwners | None) -> bool:
    """Anyone who may widen on that patch (or the grantor when unowned) may stop a grant (R7)."""
    if not person:
        return True
    return person == grant.granted_by if owners is None else may_widen(person, owners)


class GrantStore:
    """Wider yeses kept in each home's encrypted records so stops survive restarts (R7)."""

    def __init__(self, records: RecordsService) -> None:
        self._records = records

    def save(self, home_id: str, grant: Grant) -> None:
        """Persist one grant and record its id in the home's grant index."""
        self._records.put_kv(home_id, GRANTS, grant.grant_id, grant.model_dump_json())
        raw = self._records.get_kv(home_id, GRANT_INDEX, "ids")
        ids = [] if raw is None else [str(i) for i in json.loads(raw)]
        self._records.put_kv(home_id, GRANT_INDEX, "ids", json.dumps([*ids, grant.grant_id]))

    def get(self, home_id: str, grant_id: str) -> Grant | None:
        """Load one grant of this home, or None."""
        raw = self._records.get_kv(home_id, GRANTS, grant_id)
        return None if raw is None else Grant.model_validate_json(raw)

    def list(self, home_id: str, *, include_stopped: bool = False) -> list[Grant]:
        """Return this home's grants, omitting stopped ones unless asked."""
        raw = self._records.get_kv(home_id, GRANT_INDEX, "ids")
        ids = [] if raw is None else [str(i) for i in json.loads(raw)]
        found = [g for gid in ids if (g := self.get(home_id, gid)) is not None]
        return found if include_stopped else [g for g in found if not g.stopped]

    def stop(self, home_id: str, grant: Grant) -> bool:
        """Mark an existing grant stopped."""
        stopped = grant.model_copy(update={"stopped": True}).model_dump_json()
        self._records.put_kv(home_id, GRANTS, grant.grant_id, stopped)
        return True

    def stop_for_patch(self, home_id: str, patch_id: str) -> int:
        """Stop every active wider yes belonging to ``patch_id`` (019 R3)."""
        count = 0
        for grant in self.list(home_id):
            if grant.patch_id == patch_id:
                self.stop(home_id, grant)
                count += 1
        return count


def asked_from_for(
    job: Job, target_digest: str, owners: PatchOwners | None, grants: GrantStore
) -> AskedFrom:
    """Build the verified AskedFrom context passed to the gate for one job step."""
    current_owners = effective_owners(owners, job.claimed_by)
    saved = tuple(grants.list(job.home_id)) if current_owners is not None else ()
    return AskedFrom(job.patch_id, target_digest, current_owners, saved)


def offers_for_waiting(
    parts: JobParts,
    job: Job,
    waiting: Waiting,
    *,
    person: str,
    asked_from: AskedFrom,
) -> tuple[Length, ...]:
    """Return the lengths of yes ``person`` may choose for ``waiting``."""
    if not person or asked_from.owners is None:
        return ("once",)
    choice = choices(parts.registry, job).get(waiting.ability_id)
    if choice is None:
        return ()
    scope = GateScope(patch_shared=not asked_from.owners.personal)
    req = gate_request(job, choice, waiting.value, parts.clock.now(deadline_s=1.0), scope)
    return parts.gate.offers(person, req, asked_from)


def maybe_save_grant(
    parts: JobParts,
    grants: GrantStore,
    job: Job,
    step: tuple[Choice, Waiting],
    answer: Answer,
) -> None:
    """Ask the gate whether this answer creates a wider yes, and persist it if so."""
    if answer.lasts == "once" or not answer.person:
        return
    choice, waiting = step
    owners = parts.patch_owners(job.home_id, job.patch_id)
    af = asked_from_for(job, waiting.target_digest, owners, grants)
    shared = True if af.owners is None else not af.owners.personal
    req = gate_request(
        job, choice, waiting.value, parts.clock.now(deadline_s=1.0), GateScope(patch_shared=shared)
    )
    created = parts.gate.widen(req, af, answer)
    if created is not None:
        grants.save(job.home_id, created)


def claim_atomic(
    store: JobStore,
    home_id: str,
    job_id: str,
    *,
    claimant: tuple[str, str],
    owners: PatchOwners | None,
) -> ClaimStatus:
    """Claim a shared-patch job under the home lock so concurrent callers get one winner."""
    person, membership = claimant
    job = store.load(home_id, job_id)
    if job is None:
        return "not_found"
    if not can_claim_job(person, owners):
        return "not_allowed"
    if job.claimed_by == person and (
        not job.claimed_membership or job.claimed_membership == membership
    ):
        return "already_yours"
    if job.claimed_by:
        return "taken"
    job.claimed_by = person
    job.claimed_membership = membership
    store.save(job)
    return "claimed"


def collect_pending(
    parts: JobParts,
    store: JobStore,
    grants: GrantStore,
    home_id: str,
    *,
    caller: tuple[str, str] = ("", ""),
) -> tuple[list[Approval], list[tuple[Job, Waiting]]]:
    """Return active approvals visible to ``caller`` plus any expired waiting steps."""
    person, membership = caller
    now_s = parts.clock.now(deadline_s=1.0)
    found: list[Approval] = []
    expired: list[tuple[Job, Waiting]] = []
    for approval_id in store.waiting_ids(home_id):
        job_id = store.job_of(home_id, approval_id)
        job = None if job_id is None else store.load(home_id, job_id)
        waiting = None if job is None else job.waiting
        if job is None or waiting is None or waiting.approval_id != approval_id:
            continue
        if waiting.expires_at <= now_s:
            expired.append((job, waiting))
            continue
        owners = parts.patch_owners(home_id, job.patch_id)
        if not can_see_job(person, job, owners, membership=membership):
            continue
        af = asked_from_for(job, waiting.target_digest, owners, grants)
        offers = offers_for_waiting(parts, job, waiting, person=person, asked_from=af)
        found.append(approval_for(job, waiting, offers=offers))
    return found, expired


def stop_grant_checked(
    parts: JobParts, grants: GrantStore, home_id: str, grant_id: str, *, person: str = ""
) -> bool:
    """Stop a grant only when it exists and ``person`` is allowed to stop it."""
    grant = grants.get(home_id, grant_id)
    if grant is None:
        return False
    owners = parts.patch_owners(home_id, grant.patch_id)
    return can_stop_grant(person, grant, owners) and grants.stop(home_id, grant)


def deliverable_route(
    parts: JobParts,
    store: JobStore,
    target: tuple[str, str, str],
    *,
    caller: tuple[str, str] = ("", ""),
) -> bool:
    """Recheck persisted routing and live claimant eligibility before queued delivery (R8)."""
    home_id, job_id, patch_id = target
    person, membership = caller
    job = store.load(home_id, job_id)
    if job is None:
        return False
    if job.claimed_by:
        owners = parts.patch_owners(home_id, job.patch_id)
        return _claim_matches(job, person, membership, owners)
    return patch_id == job.patch_id


def allow_answer(
    job: Job, *, caller: tuple[str, str], claim: bool, owners: PatchOwners | None
) -> bool:
    """Verify live caller access and apply an optional claim before consuming an approval."""
    person, membership = caller
    if not can_see_job(person, job, owners, membership=membership):
        return False
    if claim:
        if not can_claim_job(person, owners) or job.claimed_by not in ("", person):
            return False
        job.claimed_by = person
        job.claimed_membership = membership
    return True

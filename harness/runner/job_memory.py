"""Per-call memory context assembly and R9 provider export enforcement (Spec 008 T04)."""

from harness.gate.memory_export import ExportCheck, ExportGrant, check_memory_export
from harness.gate.wider import PatchOwners
from harness.ports.engine import MemoryContext, MemorySupplier
from harness.records.export_grants import StoredExportGrant
from harness.records.memory import TalkTurn
from harness.runner.job_record import Job
from harness.runner.job_types import JobParts


def _patch_scope(owners: PatchOwners | None) -> tuple[str, str, str, str, tuple[str, ...]]:
    """Return (session_scope, owner_scope, owner, verified_person, patch_members)."""
    if owners is not None and owners.personal and len(owners.people) == 1:
        person = owners.people[0]
        return f"personal:{person}", "personal", person, person, owners.people
    people = owners.people if owners is not None else ()
    return "shared", "shared", "shared", "", people


def scope_for(parts: JobParts, home_id: str, patch_id: str) -> str:
    """Return the verified session scope for ``(home_id, patch_id)`` right now."""
    if parts.memory is None:
        return ""
    owners = parts.patch_owners(home_id, patch_id)
    session_scope, _, _, _, _ = _patch_scope(owners)
    return session_scope


def current_session_scope(parts: JobParts, job: Job) -> str:
    """Return the verified session scope for ``job``'s patch right now."""
    return scope_for(parts, job.home_id, job.patch_id)


def _to_gate_grant(stored: StoredExportGrant) -> ExportGrant:
    return ExportGrant(
        grant_id=stored.grant_id,
        home_id=stored.home_id,
        data_class=stored.data_class,
        owner_scope=stored.owner_scope,
        owner=stored.owner,
        provider_receiver=stored.provider_receiver,
        granted_by=stored.granted_by,
        granted_at=stored.granted_at,
        ends_at=stored.ends_at,
        stopped=stored.stopped,
    )


def memory_supplier(parts: JobParts, job: Job) -> MemorySupplier | None:
    """Return a per-call supplier re-checking patch ownership and R9 export consent."""
    memory = parts.memory
    if memory is None:
        return None

    def supply() -> MemoryContext:
        now_s = int(parts.clock.now(deadline_s=1.0))
        owners = parts.patch_owners(job.home_id, job.patch_id)
        session_scope, owner_scope, owner, person, members = _patch_scope(owners)
        if not job.accepted_scope or session_scope != job.accepted_scope:
            return MemoryContext()
        # Only an explicitly verified local engine skips R9; unknown receiver fails closed.
        local = parts.local_engine
        receiver = parts.provider_receiver
        grants = (
            tuple(_to_gate_grant(g) for g in parts.export_grants.list_grants(job.home_id))
            if not local and receiver and parts.export_grants is not None
            else ()
        )

        talk_ok = local or check_memory_export(
            ExportCheck(job.home_id, "recent_talk", owner_scope, owner, receiver, now_s),
            grants,
        )
        recent_talk = (
            tuple(t.text for t in memory.recent_talk(job.home_id, job.patch_id, session_scope))
            if talk_ok
            else ()
        )

        candidates = memory.facts_for_patch(
            job.home_id, job.patch_id, patch_owners=members, verified_person=person
        )
        allowed_facts: list[str] = []
        for fact in candidates:
            fact_owner = fact.owners[0] if fact.owner_scope == "personal" else "shared"
            if local or check_memory_export(
                ExportCheck(job.home_id, "facts", fact.owner_scope, fact_owner, receiver, now_s),
                grants,
            ):
                allowed_facts.append(fact.text)
        return MemoryContext(recent_talk=recent_talk, facts=tuple(allowed_facts))

    return supply


def record_finished_turn(parts: JobParts, job: Job, status: str, accepted_scope: str) -> None:
    """Store the finished request only if the verified scope matches when the turn was accepted."""
    if status != "finished" or parts.memory is None or not accepted_scope:
        return
    if current_session_scope(parts, job) != accepted_scope:
        return
    now_s = int(parts.clock.now(deadline_s=1.0))
    parts.memory.append_talk(
        job.home_id, job.patch_id, accepted_scope, TalkTurn("user", job.text, now_s)
    )

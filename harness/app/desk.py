"""Passes requests, approvals and undo between a verified caller and the saved jobs (HAR-3)."""

import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_grant_1 import Grant
from contracts.generated.homie_request_1 import Request
from harness.app.answers import cancel_answer, job_answer, plain, undo_answer
from harness.app.cancel_words import is_cancel_request
from harness.front_door.door import FrontDoor, VerifiedCaller
from harness.front_door.owners import ADMIN, Ownership
from harness.gate.wider import PatchOwners
from harness.ports.engine import BurstResult, EnginePort, Goal, Perform
from harness.ports.errors import EngineError
from harness.runner.job_types import JobOutcome, JobRequest, ReplyOptions
from harness.runner.jobs import Jobs

ONLY_APPROVES = "This phone only approves."
NOT_AN_APPROVER = "Only an approving phone can say yes."
UNASSIGNED_PATCH = "This patch is not assigned."
NOTHING_WAITS = "Nothing is waiting for that."
MAX_HELD = 5

OwnersLookup = Callable[[str, str], Ownership]
PatchNameLookup = Callable[[str, str], str]


@dataclass(frozen=True)
class _HeldEntry:
    """One queued patch answer bound to the patch ownership that existed when it was queued."""

    job_id: str
    answer: Answer
    owners: Ownership


def default_phone_page_dir() -> Path:
    """Return the shipped app/screens phone page directory served by default."""
    return Path(__file__).resolve().parent.parent.parent / "app" / "screens"


def is_phone(caller: VerifiedCaller) -> bool:
    """Whether this verified caller is a paired phone (admin or member)."""
    return caller.approver or caller.role in ("admin", "member")


def patch_owners_of(front_door: FrontDoor, home_id: str, patch_id: str) -> PatchOwners:
    """Read verified patch ownership from the front door for the gate/runner."""
    owned = front_door.ownership(home_id, patch_id)
    return PatchOwners(personal=owned.personal, people=owned.people, admin=ADMIN)


def is_unassigned_personal(front_door: FrontDoor, caller: VerifiedCaller) -> bool:
    """Whether ``caller`` is a personal patch with nobody assigned to it (owner decision)."""
    owned = front_door.ownership(caller.home_id, caller.patch_id)
    return owned.personal and not owned.people


def refused_caller_reason(front_door: FrontDoor, caller: VerifiedCaller) -> tuple[str, str]:
    """Return ``(log_reason, text)`` if caller may not send patch requests, else ``('', '')``."""
    if is_phone(caller):
        return "only_approves", ONLY_APPROVES
    if is_unassigned_personal(front_door, caller):
        return "not_allowed", UNASSIGNED_PATCH
    return "", ""


class NoEngine(EnginePort):
    """Stands in when the engine is off, so earlier jobs can still be read and undone."""

    def burst(
        self, goal: Goal, perform: Perform, *, max_rounds: int, deadline_s: float
    ) -> BurstResult:
        """Refuse: there is no engine to work with."""
        del goal, perform, max_rounds, deadline_s
        raise EngineError("the engine is off")


class Desk:
    """One server's saved jobs, as callers see them."""

    def __init__(
        self,
        jobs: Jobs,
        owners_of: OwnersLookup,
        patch_name_of: PatchNameLookup | None = None,
    ) -> None:
        self.jobs = jobs
        self._owners_of = owners_of
        self._patch_name_of: PatchNameLookup = patch_name_of or (lambda _h, _p: "")
        # Held in memory only, so no words are saved; a restart drops them.
        self._held: dict[tuple[str, str], list[_HeldEntry]] = {}
        self._erased: set[str] = set()
        self._held_lock = threading.Lock()  # sockets are served by several threads

    def _is_valid_held(self, home_id: str, patch_id: str, entry: _HeldEntry) -> bool:
        """Return whether a held answer still belongs to the same patch assignment and route."""
        if self._owners_of(home_id, patch_id) != entry.owners:
            return False
        return self.jobs.deliverable_to(home_id, entry.job_id, patch_id)

    def held(self, caller: VerifiedCaller, *, consume: bool = True) -> list[Answer]:
        """Return ready answers for this patch, pruning any whose ownership or claim changed."""
        key = (caller.home_id, caller.patch_id)
        with self._held_lock:
            queued = self._held.pop(key, []) if consume else list(self._held.get(key, []))
            valid = [e for e in queued if self._is_valid_held(caller.home_id, caller.patch_id, e)]
            if not consume:
                if valid:
                    self._held[key] = valid
                else:
                    self._held.pop(key, None)
        return [entry.answer for entry in valid]

    def ack_held(self, caller: VerifiedCaller, request_id: str) -> None:
        """Remove one held answer after it has been written to the patch socket."""
        key = (caller.home_id, caller.patch_id)
        with self._held_lock:
            kept = [
                item for item in self._held.get(key, []) if item.answer.request_id != request_id
            ]
            if kept:
                self._held[key] = kept
            else:
                self._held.pop(key, None)

    def forget_home(self, home_id: str) -> None:
        """Drop what is held for that home's patches and prevent re-queueing."""
        with self._held_lock:
            self._erased.add(home_id)
            for key in [key for key in self._held if key[0] == home_id]:
                del self._held[key]

    def forget_patch(self, home_id: str, patch_id: str) -> None:
        """Drop held answers and stop every wider yes when a patch is removed (019 R3)."""
        with self._held_lock:
            self._held.pop((home_id, patch_id), None)
        self.jobs.stop_grants_for_patch(home_id, patch_id)

    def start_raw(self, caller: VerifiedCaller, request: Request) -> tuple[Answer, str]:
        """Give a request no phrase knows to the engine and return ``(answer, job_id)``."""
        outcome = self.jobs.start(
            JobRequest(
                home_id=caller.home_id,
                patch_id=caller.patch_id,
                patch_parts=caller.parts,
                request_id=request.request_id,
                language=request.language,
                text=request.text,
            )
        )
        return job_answer(outcome, request.request_id), outcome.job_id

    def unknown(
        self, caller: VerifiedCaller, request: Request, engine: Callable[[], Answer] | None
    ) -> Answer | None:
        """Take words no phrase knows: cancel the waiting question, or else ask the engine.

        Cancelling needs no model, so it works with the engine off or out of budget.
        """
        if is_cancel_request(request.text):
            closed = self.jobs.cancel_waiting(caller.home_id, caller.patch_id, request.request_id)
            if closed is not None:
                return cancel_answer(request, closed)
        return engine() if engine is not None and request.text.strip() else None

    def start_direct(
        self, caller: VerifiedCaller, request: Request, ability_id: str, value: str
    ) -> Answer:
        """Open a phone approval job for a matched phrase whose gate decision is ask."""
        req = JobRequest(
            home_id=caller.home_id,
            patch_id=caller.patch_id,
            patch_parts=caller.parts,
            request_id=request.request_id,
            language=request.language,
            text=request.text,
            direct=(ability_id, value),
        )
        return job_answer(self.jobs.start(req), request.request_id)

    def undo(self, caller: VerifiedCaller, request: Request) -> Answer | None:
        """Take back the last job of this patch, or None when the last change was not a job."""
        job_id = self.jobs.last_change(caller.home_id, caller.patch_id)
        if not job_id:
            return None
        count, kept = self.jobs.undo(caller.home_id, job_id, request_id=request.request_id)
        return undo_answer(request, kept, undone=count)

    def changed_without_a_job(self, caller: VerifiedCaller) -> None:
        """A known phrase made a change, so undo now means that one."""
        self.jobs.forget_last(caller.home_id, caller.patch_id)

    def waiting(self, caller: VerifiedCaller) -> list[Approval]:
        """What this caller is asked to approve, stamped with server patch names (019 R1)."""
        if not is_phone(caller):
            return []
        raw = self.jobs.pending(caller.home_id, person=caller.person, membership=caller.patch_id)
        return [
            item.model_copy(
                update={
                    "patch_name": self._patch_name_of(
                        caller.home_id, self.jobs.patch_id_of_job(caller.home_id, item.job_id)
                    )
                }
            )
            for item in raw
        ]

    def grants(self, caller: VerifiedCaller) -> list[Grant]:
        """List active wider yeses visible to this phone, stamped with server patch names."""
        if not is_phone(caller):
            return []
        all_grants = [
            g.model_copy(update={"patch_name": self._patch_name_of(caller.home_id, g.patch_id)})
            for g in self.jobs.grants(caller.home_id)
        ]
        if caller.approver or caller.role == "admin":
            return all_grants
        return [
            grant
            for grant in all_grants
            if grant.granted_by == caller.person
            or caller.person in self._owners_of(caller.home_id, grant.patch_id).people
        ]

    def stop_grant(self, caller: VerifiedCaller, grant_id: str) -> bool:
        """Stop one wider yes if this verified phone caller is allowed to (R7)."""
        if not is_phone(caller):
            return False
        return self.jobs.stop_grant(caller.home_id, grant_id, person=caller.person)

    def handle_grant(self, caller: VerifiedCaller, grant: Grant) -> Answer:
        """Stop one active grant from a verified phone over the WebSocket (R7)."""
        if grant.stopped and self.stop_grant(caller, grant.grant_id):
            return plain(grant.grant_id, "en", "done", "Stopped.")
        return plain(grant.grant_id, "en", "refused", NOT_AN_APPROVER)

    def decide_raw(
        self, caller: VerifiedCaller, approval: Approval
    ) -> tuple[Answer, JobOutcome | None]:
        """Take a person's yes or no, returning both the phone answer and job outcome."""
        asked = approval.approval_id
        if not is_phone(caller) or approval.decision == "pending":
            return plain(asked, "en", "refused", NOT_AN_APPROVER), None
        reply = ReplyOptions(
            person=caller.person,
            membership=caller.patch_id,
            lasts=approval.lasts,
            until=approval.until,
            claim=approval.claim,
        )
        outcome = self.jobs.answer(
            caller.home_id, asked, yes=approval.decision == "yes", reply=reply
        )
        if outcome is None:
            return plain(asked, "en", "failed", NOTHING_WAITS), None
        if self.jobs.deliverable_to(caller.home_id, outcome.job_id, outcome.patch_id):
            key = (caller.home_id, outcome.patch_id)
            ready = job_answer(outcome, outcome.request_id)
            entry = _HeldEntry(
                job_id=outcome.job_id,
                answer=ready,
                owners=self._owners_of(caller.home_id, outcome.patch_id),
            )
            with self._held_lock:
                if caller.home_id not in self._erased:
                    prev = [
                        item
                        for item in self._held.get(key, [])
                        if item.answer.request_id != ready.request_id
                    ]
                    self._held[key] = [*prev, entry][-MAX_HELD:]
        return job_answer(outcome, asked), outcome

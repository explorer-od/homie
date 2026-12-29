"""Passes requests, approvals and undo between a verified caller and the saved jobs (HAR-3)."""

import threading

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_grant_1 import Grant
from contracts.generated.homie_request_1 import Request
from harness.app.answers import job_answer, plain, undo_answer
from harness.front_door.door import FrontDoor, VerifiedCaller
from harness.front_door.owners import ADMIN
from harness.gate.wider import PatchOwners
from harness.ports.engine import BurstResult, EnginePort, Goal, Perform
from harness.ports.errors import EngineError
from harness.runner.job_types import JobRequest, ReplyOptions
from harness.runner.jobs import Jobs

ONLY_APPROVES = "This phone only approves."
NOT_AN_APPROVER = "Only an approving phone can say yes."
UNASSIGNED_PATCH = "This patch is not assigned."
NOTHING_WAITS = "Nothing is waiting for that."
MAX_HELD = 5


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

    def __init__(self, jobs: Jobs) -> None:
        self.jobs = jobs
        # Held in memory only, so no words are saved; a restart drops them.
        self._held: dict[tuple[str, str], list[tuple[str, Answer]]] = {}
        self._erased: set[str] = set()
        self._held_lock = threading.Lock()  # sockets are served by several threads

    def held(self, caller: VerifiedCaller, *, consume: bool = True) -> list[Answer]:
        """Return ready answers for this patch, rechecking live claim routing before delivery."""
        key = (caller.home_id, caller.patch_id)
        with self._held_lock:
            queued = self._held.pop(key, []) if consume else list(self._held.get(key, []))
        return [
            ans
            for job_id, ans in queued
            if self.jobs.deliverable_to(caller.home_id, job_id, caller.patch_id)
        ]

    def ack_held(self, caller: VerifiedCaller, request_id: str) -> None:
        """Remove one held answer after it has been written to the patch socket."""
        key = (caller.home_id, caller.patch_id)
        with self._held_lock:
            kept = [item for item in self._held.get(key, []) if item[1].request_id != request_id]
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

    def start(self, caller: VerifiedCaller, request: Request) -> Answer:
        """Give a request no phrase knows to the engine."""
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
        return job_answer(outcome, request.request_id)

    def undo(self, caller: VerifiedCaller, request: Request) -> Answer | None:
        """Take back the last job of this patch, or None when the last change was not a job."""
        job_id = self.jobs.last_change(caller.home_id, caller.patch_id)
        if not job_id:
            return None
        _count, kept = self.jobs.undo(caller.home_id, job_id, request_id=request.request_id)
        return undo_answer(request, kept)

    def changed_without_a_job(self, caller: VerifiedCaller) -> None:
        """A known phrase made a change, so undo now means that one."""
        self.jobs.forget_last(caller.home_id, caller.patch_id)

    def waiting(self, caller: VerifiedCaller) -> list[Approval]:
        """What this caller is asked to approve; a patch is asked nothing."""
        return self.jobs.pending(caller.home_id, person=caller.person) if is_phone(caller) else []

    def grants(self, caller: VerifiedCaller) -> list[Grant]:
        """List active wider yeses for this caller's home (R7)."""
        return self.jobs.grants(caller.home_id) if is_phone(caller) else []

    def stop_grant(self, caller: VerifiedCaller, grant_id: str) -> bool:
        """Stop one wider yes if this verified phone caller is allowed to (R7)."""
        if not is_phone(caller):
            return False
        return self.jobs.stop_grant(caller.home_id, grant_id, person=caller.person)

    def decide(self, caller: VerifiedCaller, approval: Approval) -> Answer:
        """Take a person's yes or no, only from a verified phone."""
        asked = approval.approval_id
        if not is_phone(caller) or approval.decision == "pending":
            return plain(asked, "en", "refused", NOT_AN_APPROVER)
        reply = ReplyOptions(
            person=caller.person,
            lasts=approval.lasts,
            until=approval.until,
            claim=approval.claim,
        )
        outcome = self.jobs.answer(
            caller.home_id, asked, yes=approval.decision == "yes", reply=reply
        )
        if outcome is None:
            return plain(asked, "en", "failed", NOTHING_WAITS)
        if self.jobs.deliverable_to(caller.home_id, outcome.job_id, outcome.patch_id):
            key = (caller.home_id, outcome.patch_id)
            ready = job_answer(outcome, outcome.request_id)
            with self._held_lock:
                if caller.home_id not in self._erased:
                    prev = [
                        item
                        for item in self._held.get(key, [])
                        if item[1].request_id != ready.request_id
                    ]
                    self._held[key] = [*prev, (outcome.job_id, ready)][-MAX_HELD:]
        return job_answer(outcome, asked)

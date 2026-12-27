"""Passes requests, approvals and undo between a verified caller and the saved jobs (HAR-3)."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_request_1 import Request
from harness.app.answers import job_answer, plain, undo_answer
from harness.front_door.door import VerifiedCaller
from harness.gate.gate import ToolEffect
from harness.ports.engine import BurstResult, EnginePort, Goal, Perform
from harness.ports.errors import EngineError
from harness.ports.tools import ToolPort
from harness.runner.job_types import JobRequest
from harness.runner.jobs import Jobs

ONLY_APPROVES = "This phone only approves."
NOT_AN_APPROVER = "Only an approving phone can say yes."
NOTHING_WAITS = "Nothing is waiting for that."
DEFAULT_REVIEWED_TOOLS: Mapping[tuple[str, str], ToolEffect] = MappingProxyType(
    {("shop", "price"): "looks"}
)


@dataclass(frozen=True)
class EngineLinks:
    """The engine and the tool connections, when the server has them."""

    engine: EnginePort | None = None
    tools: ToolPort | None = None
    reviewed_tools: Mapping[tuple[str, str], ToolEffect] = DEFAULT_REVIEWED_TOOLS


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
        _count, kept = self.jobs.undo(caller.home_id, job_id)
        return undo_answer(request, kept)

    def changed_without_a_job(self, caller: VerifiedCaller) -> None:
        """A known phrase made a change, so undo now means that one."""
        self.jobs.forget_last(caller.home_id, caller.patch_id)

    def waiting(self, caller: VerifiedCaller) -> list[Approval]:
        """What this caller is asked to approve; a patch is asked nothing."""
        return self.jobs.pending(caller.home_id) if caller.approver else []

    def decide(self, caller: VerifiedCaller, approval: Approval) -> Answer:
        """Take a person's yes or no, only from an approving phone."""
        asked = approval.approval_id
        if not caller.approver or approval.decision == "pending":
            return plain(asked, "en", "refused", NOT_AN_APPROVER)
        outcome = self.jobs.answer(caller.home_id, asked, yes=approval.decision == "yes")
        if outcome is None:
            return plain(asked, "en", "failed", NOTHING_WAITS)
        return job_answer(outcome, asked)

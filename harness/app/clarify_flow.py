"""Routes live clarification asks/replies and request-handler error wrapping."""

from collections.abc import Callable

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_request_1 import Request
from harness.app.answers import plain
from harness.delivery.clarify import (
    Clarification,
    ClarificationBook,
    ReplyInput,
    bind_reply_text,
    reply_outcome_answer,
)
from harness.front_door.door import VerifiedCaller
from harness.gate.gate import GateRequest
from harness.planner.planner import PlanOutcome
from harness.ports.errors import PortError
from harness.runner.runner import RunResult

DEFAULT_CLARIFY_TTL_S = 300.0


class HandlerCrashError(Exception):
    """The request handler broke; the request still gets one failure answer (HAR-3)."""


def run_handler(work: Callable[[], Answer]) -> Answer:
    """Run the handler, turning any way it breaks into HandlerCrashError."""
    try:
        return work()
    except Exception as exc:
        raise HandlerCrashError from exc


def error_answer(request_id: str, language: str, text: str) -> Answer:
    """Return a failure answer with signal='error'."""
    return plain(request_id, language, "failed", text).model_copy(update={"signal": "error"})


def not_noted(exc: PortError) -> RunResult:
    """Return a failed RunResult when recording an undo note fails."""
    return RunResult(status="failed", reason="execution_error", error=type(exc).__name__)


def build_gate_request(
    caller: VerifiedCaller, plan: PlanOutcome, digest: str, now_s: float, *, private: bool
) -> GateRequest:
    """Build one GateRequest for a matched planner ability."""
    return GateRequest(
        caller.home_id,
        caller.parts,
        plan.item_id,
        plan.ability_id,
        digest,
        now_s,
        private=private,
        after_outside_text=False,
    )


def reply_if_clarification(
    book: ClarificationBook,
    caller: VerifiedCaller,
    request: Request,
    now_s: float,
    *,
    resume: Callable[[Request], Answer] | None = None,
) -> Answer | None:
    """Route a request carrying conversation_id + question_id and resume on acceptance."""
    if not (request.conversation_id and request.question_id):
        return None
    incoming = ReplyInput(
        home_id=caller.home_id,
        conversation_id=request.conversation_id,
        question_id=request.question_id,
        text=request.text,
        now_s=now_s,
        person=caller.person,
        patch_id=caller.patch_id,
    )
    match = book.reply(incoming)
    if match.status == "accepted" and match.original_text and resume is not None:
        resumed = request.model_copy(
            update={
                "request_id": match.job_id,
                "text": bind_reply_text(match.original_text, match.value),
                "conversation_id": "",
                "question_id": "",
            }
        )
        return resume(resumed)
    return reply_outcome_answer(match.status, request, caller.parts)


def ask_clarification(
    book: ClarificationBook, caller: VerifiedCaller, request: Request, prompt: str, now_s: float
) -> Answer:
    """Persist and deliver a clarifying question fitted to the patch's live working outputs."""
    conv_id = request.conversation_id or f"conv-{request.request_id}"
    item = Clarification(
        home_id=caller.home_id,
        conversation_id=conv_id,
        question_id=request.request_id,
        job_id=request.request_id,
        patch_id=caller.patch_id,
        prompt=prompt,
        options=(),
        expires_at=now_s + DEFAULT_CLARIFY_TTL_S,
        language=request.language,
        original_text=request.text.rstrip("?").strip(),
    )
    return book.ask_and_deliver(item, caller.parts, now_s)


def declared_units(
    registry: object,
    home_id: str,
    parts: tuple[str, ...],
    original_text: str = "",
    *,
    item_id: str = "",
) -> tuple[str, ...]:
    """Stub."""
    raise NotImplementedError

"""Routes live clarification asks/replies and request-handler error wrapping."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import cast

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_request_1 import Request
from harness.app.answers import plain
from harness.delivery.clarify import (
    Clarification,
    ClarificationBook,
    ReplyInput,
    bind_reply_text,
    reply_outcome_answer,
)
from harness.delivery.clarify_units import normalize_units
from harness.front_door.door import VerifiedCaller
from harness.gate.gate import GateRequest
from harness.planner.planner import Planner, PlanOutcome
from harness.ports.errors import PortError
from harness.registry.registry import Registry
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


def _item_matches_text(item: object, text: str) -> bool:
    """Whether any phrase pattern of ``item`` matches ``text`` (stripping trailing '?')."""
    clean = text.rstrip("?").strip()
    if not clean:
        return False
    abilities = getattr(item, "abilities", ())
    for ability in abilities:
        for phrase in getattr(ability, "phrases", ()):
            if re.fullmatch(phrase.pattern, clean, re.IGNORECASE):
                return True
    return False


def _units_of(item: Item) -> tuple[str, ...]:
    extra = cast("dict[str, object]", item.model_extra or {})
    raw: object = extra.get("units")
    if not isinstance(raw, list):
        return ()
    return normalize_units([u for u in cast("list[object]", raw) if isinstance(u, str)])


def declared_units(
    registry: Registry,
    home_id: str,
    parts: tuple[str, ...],
    original_text: str = "",
    *,
    item_id: str = "",
) -> tuple[str, ...]:
    """Return unit tokens for ONLY the single selected or uniquely matching skill (never pooled)."""
    offered = registry.offered_on(home_id, parts)
    if item_id:
        selected = next((it for it in offered if it.id == item_id), None)
        return _units_of(selected) if selected is not None else ()
    matched = [it for it in offered if _item_matches_text(it, original_text)]
    if len(matched) != 1:
        return ()
    return _units_of(matched[0])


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
                "text": bind_reply_text(match.original_text, match.value, units=match.units),
                "conversation_id": "",
                "question_id": "",
            }
        )
        return resume(resumed)
    return reply_outcome_answer(match.status, request, caller.parts)


@dataclass(frozen=True)
class ClarifyAsk:
    """Inputs for opening a persisted clarification question."""

    caller: VerifiedCaller
    request: Request
    prompt: str
    now_s: float
    units: tuple[str, ...] = ()


def ask_clarification(book: ClarificationBook, ask: ClarifyAsk) -> Answer:
    """Persist and deliver a clarifying question fitted to the patch's live working outputs."""
    conv_id = ask.request.conversation_id or f"conv-{ask.request.request_id}"
    item = Clarification(
        home_id=ask.caller.home_id,
        conversation_id=conv_id,
        question_id=ask.request.request_id,
        job_id=ask.request.request_id,
        patch_id=ask.caller.patch_id,
        prompt=ask.prompt,
        options=(),
        expires_at=ask.now_s + DEFAULT_CLARIFY_TTL_S,
        language=ask.request.language,
        original_text=ask.request.text.rstrip("?").strip(),
        units=normalize_units(ask.units),
    )
    return book.ask_and_deliver(item, ask.caller.parts, ask.now_s)


def ask_for_plan(
    book: ClarificationBook, registry: Registry, ask: ClarifyAsk, item_id: str
) -> Answer:
    """Open a clarification bound to the single matched skill's declared units."""
    u = declared_units(
        registry, ask.caller.home_id, ask.caller.parts, ask.request.text, item_id=item_id
    )
    return ask_clarification(
        book, ClarifyAsk(ask.caller, ask.request, ask.prompt, ask.now_s, units=u)
    )


def plan_for_request(
    planner: Planner, registry: Registry, caller: VerifiedCaller, request: Request
) -> tuple[Request, PlanOutcome]:
    """Match a known phrase in the request language first, else any phrase language (023 R3)."""
    plan = planner.plan(caller.home_id, caller.parts, request)
    if plan.kind != "unsupported":
        return request, plan
    req_base = request.language.split("-", maxsplit=1)[0].lower()
    seen: list[str] = []
    for item in registry.offered_on(caller.home_id, caller.parts):
        for ability in item.abilities:
            for phrase in ability.phrases:
                lang = phrase.language
                if lang.split("-", maxsplit=1)[0].lower() != req_base and lang not in seen:
                    seen.append(lang)
    for lang in seen:
        alt_req = request.model_copy(update={"language": lang})
        alt = planner.plan(caller.home_id, caller.parts, alt_req)
        if alt.kind != "unsupported":
            return alt_req, alt
    return request, plan

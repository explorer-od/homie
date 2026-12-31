"""Context-aware clarification across working outputs, claims and restart (DEL-1, DEL-2)."""

import json
import re
import threading
from collections.abc import Callable
from dataclasses import asdict, dataclass
from itertools import pairwise
from typing import Literal

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_request_1 import Request
from harness.delivery.delivery import DeliveryTarget, deliver
from harness.records.service import RecordsService

ClarifyChannel = Literal["spoken", "audio_visual", "visual", "phone", "suspended"]
ReplyStatus = Literal[
    "accepted",
    "ambiguous",
    "expired",
    "duplicate",
    "stale",
    "cancelled",
    "unknown",
    "forbidden",
]
CLARIFY_NAMESPACE = "clarify"
_CANCEL_WORDS = frozenset({"no", "cancel", "stop", "nevermind", "नहीं", "रद्द", "नाही", "नको"})
_CANCEL_PHRASES = frozenset({("never", "mind"), ("forget", "it"), ("drop", "it")})
_CONFIRM_WORDS = frozenset({"yes", "ok", "okay", "sure", "confirm", "हाँ", "हो"})
_QTY_UNITS = (
    "bottle|bottles|pack|packs|piece|pieces|unit|units|box|boxes|"
    "bag|bags|can|cans|jar|jars|bar|bars|tube|tubes|sachet|sachets|dozen"
)
_QTY_RE = re.compile(
    rf"\b\d+(?:\s*(?:ml|l|g|kg|pcs)|\s+(?:{_QTY_UNITS}))\b|\b\d+\b",
    re.IGNORECASE,
)
_REPLY_TEXT: dict[str, dict[str, str]] = {
    "forbidden": {
        "en": "This question can only be answered where it was asked.",
        "hi": "इस प्रश्न का उत्तर केवल वहीं दिया जा सकता है जहाँ यह पूछा गया था।",
        "mr": "या प्रश्नाचे उत्तर फक्त जिथे विचारले तिथेच देता येते.",
    },
    "cancelled": {
        "en": "Cancelled.",
        "hi": "रद्द कर दिया गया।",
        "mr": "रद्द केले.",
    },
    "ambiguous": {
        "en": "Please answer clearly or say cancel.",
        "hi": "कृपया स्पष्ट उत्तर दें या रद्द कहें।",
        "mr": "कृपया स्पष्ट उत्तर द्या किंवा रद्द म्हणा.",
    },
    "closed": {
        "en": "That question is no longer open.",
        "hi": "यह प्रश्न अब खुला नहीं है।",
        "mr": "हा प्रश्न आता खुला नाही.",
    },
}


def is_cancel_reply(text: str) -> bool:
    """Whether ``text`` cancels the pending clarification."""
    tokens = [tok for part in text.strip().lower().split() if (tok := part.strip(" ,.!?;:"))]
    if any(tok in _CANCEL_WORDS for tok in tokens):
        return True
    return any(pair in _CANCEL_PHRASES for pair in pairwise(tokens))


def _is_confirm(clean: str, original_text: str = "") -> bool:
    if clean in _CONFIRM_WORDS:
        return True
    if "," not in clean or not original_text:
        return False
    head, tail = (part.strip() for part in clean.split(",", 1))
    orig_words = {tok.strip(" ,.!?;:") for tok in original_text.lower().split() if tok}
    tail_words = [tok.strip(" ,.!?;:") for tok in tail.split() if tok]
    return head in _CONFIRM_WORDS and bool(tail_words) and all(w in orig_words for w in tail_words)


def _quantity_fields(text: str, reply_clean: str = "") -> list[re.Match[str]]:
    ms = list(_QTY_RE.finditer(text))
    return [m for m in ms if not m.group().isdigit()] or (ms if reply_clean.isdigit() else [])


def is_valid_answer(text: str, options: tuple[str, ...], original_text: str = "") -> bool:
    """Validate confirmation, option, or quantity reply."""
    clean = text.strip().lower().strip(" .!,?;:")
    if options:
        return clean in {opt.strip().lower() for opt in options}
    return _is_confirm(clean, original_text) or (
        bool(_QTY_RE.fullmatch(clean)) and len(_quantity_fields(original_text, clean)) <= 1
    )


def bind_reply_text(original_text: str, reply_text: str) -> str:
    """Apply validated reply to ``original_text``."""
    clean, lower = reply_text.strip(), reply_text.strip().lower().strip(" .!,?;:")
    if _is_confirm(lower, original_text):
        return original_text
    f = _quantity_fields(original_text, lower)
    if len(f) == 1:
        return original_text[: f[0].start()] + clean + original_text[f[0].end() :]
    return f"{original_text} {clean}"


def reply_outcome_answer(
    status: ReplyStatus, request: Request, working_parts: tuple[str, ...]
) -> Answer:
    """Build a localized, capability-adapted Answer for a non-resumed clarification reply."""
    bucket = status if status in _REPLY_TEXT else "closed"
    lang = request.language if request.language in _REPLY_TEXT[bucket] else "en"
    text = _REPLY_TEXT[bucket][lang]
    ans_status: Literal["ask", "refused", "failed"] = (
        "ask"
        if status == "ambiguous"
        else "refused"
        if status in ("forbidden", "cancelled")
        else "failed"
    )
    raw = Answer(
        format="homie.answer/1",
        request_id=request.request_id,
        status=ans_status,
        spoken=text,
        shown=text,
        language=request.language,
        conversation_id=request.conversation_id if status == "ambiguous" else "",
        question_id=request.question_id if status == "ambiguous" else "",
    )
    adapted = deliver(raw, DeliveryTarget(working_parts=working_parts)).patch_answer
    if status == "ambiguous":
        return adapted.model_copy(
            update={
                "conversation_id": request.conversation_id,
                "question_id": request.question_id,
            }
        )
    return adapted


@dataclass
class Clarification:
    """One pending clarifying question tied to a home, conversation, job and patch."""

    home_id: str
    conversation_id: str
    question_id: str
    job_id: str
    patch_id: str
    prompt: str
    options: tuple[str, ...]
    expires_at: float
    language: str = "en"
    original_text: str = ""
    private: bool = False
    claimed_by: str = ""
    answered: bool = False
    cancelled: bool = False


@dataclass(frozen=True)
class ReplyInput:
    """One caller reply attempting to answer a pending clarification question."""

    home_id: str
    conversation_id: str
    question_id: str
    text: str
    now_s: float
    person: str = ""
    patch_id: str = ""


@dataclass(frozen=True)
class ReplyMatch:
    """Result of matching a caller's reply against a pending clarification."""

    status: ReplyStatus
    job_id: str = ""
    value: str = ""
    original_text: str = ""


def choose_channel(
    working_parts: tuple[str, ...], *, private: bool = False, claimed_by: str = ""
) -> ClarifyChannel:
    """Select the clarification channel from live working outputs and privacy state."""
    if private or claimed_by:
        return "phone"
    parts = set(working_parts)
    if "speaker" in parts and "screen" in parts:
        return "audio_visual"
    if "speaker" in parts:
        return "spoken"
    if "screen" in parts:
        return "visual"
    return "suspended"


def _serialize(item: Clarification) -> str:
    data = asdict(item)
    data["options"] = list(item.options)
    return json.dumps(data)


def _deserialize(raw: str) -> Clarification:
    data = json.loads(raw)
    return Clarification(
        home_id=str(data["home_id"]),
        conversation_id=str(data["conversation_id"]),
        question_id=str(data["question_id"]),
        job_id=str(data["job_id"]),
        patch_id=str(data["patch_id"]),
        prompt=str(data["prompt"]),
        options=tuple(str(o) for o in data["options"]),
        expires_at=float(data["expires_at"]),
        language=str(data["language"]),
        original_text=str(data.get("original_text", "")),
        private=bool(data["private"]),
        claimed_by=str(data["claimed_by"]),
        answered=bool(data["answered"]),
        cancelled=bool(data["cancelled"]),
    )


class ClarificationBook:
    """Tracks independent clarification conversations with encrypted persistence."""

    def __init__(self, records: RecordsService | None = None) -> None:
        self._records = records
        self._active: dict[tuple[str, str], Clarification] = {}
        self._erased: set[str] = set()
        self._lock = threading.Lock()

    def _save(self, item: Clarification) -> None:
        if item.home_id in self._erased:
            return
        self._active[(item.home_id, item.conversation_id)] = item
        if self._records is not None:
            self._records.put_kv(
                item.home_id, CLARIFY_NAMESPACE, item.conversation_id, _serialize(item)
            )

    def _load(self, home_id: str, conversation_id: str) -> Clarification | None:
        if home_id in self._erased:
            return None
        key = (home_id, conversation_id)
        item = self._active.get(key)
        if item is not None or self._records is None:
            return item
        raw = self._records.get_kv(home_id, CLARIFY_NAMESPACE, conversation_id)
        if raw is None:
            return None
        loaded = _deserialize(raw)
        self._active[key] = loaded
        return loaded

    def forget_home(self, home_id: str) -> None:
        """Drop all cached open questions for an erased home."""
        self._erased.add(home_id)
        for key in [k for k in self._active if k[0] == home_id]:
            del self._active[key]

    def ask(self, item: Clarification) -> None:
        """Register and persist a question, replacing any older open question in that convo."""
        self._save(item)

    def claim_private(
        self,
        home_id: str,
        conversation_id: str,
        person: str,
        *,
        eligible: Callable[[str], bool],
    ) -> bool:
        """Move an open clarification privately to ``person``'s phone if eligible and unclaimed."""
        clean = person.strip()
        item = self._load(home_id, conversation_id)
        if not clean or item is None or item.claimed_by or not eligible(clean):
            return False
        item.claimed_by = clean
        item.private = True
        self._save(item)
        return True

    def deliver_question(
        self,
        home_id: str,
        conversation_id: str,
        working_parts: tuple[str, ...],
        now_s: float,
    ) -> tuple[ClarifyChannel, Answer | None] | None:
        """Re-evaluate working outputs and return ``(channel, answer)`` or None if expired."""
        item = self._load(home_id, conversation_id)
        if item is None or now_s >= item.expires_at:
            return None
        channel = choose_channel(working_parts, private=item.private, claimed_by=item.claimed_by)
        if channel == "suspended":
            return channel, None
        raw = Answer(
            format="homie.answer/1",
            request_id=item.question_id,
            status="ask",
            spoken=item.prompt,
            shown=item.prompt,
            lines=list(item.options),
            language=item.language,
            conversation_id=item.conversation_id,
            question_id=item.question_id,
        )
        if channel == "phone":
            return channel, raw
        adapted = deliver(raw, DeliveryTarget(working_parts=working_parts)).patch_answer
        return channel, adapted.model_copy(
            update={"conversation_id": item.conversation_id, "question_id": item.question_id}
        )

    @staticmethod
    def _reject_reason(item: Clarification, incoming: ReplyInput) -> ReplyStatus | None:
        wrong_claimant = (item.private and not item.claimed_by) or (
            item.claimed_by and incoming.person != item.claimed_by
        )
        wrong_patch = (
            not item.claimed_by and bool(item.patch_id) and incoming.patch_id != item.patch_id
        )
        if wrong_claimant or wrong_patch:
            return "forbidden"
        if item.cancelled:
            return "cancelled"
        if item.question_id != incoming.question_id:
            return "stale"
        if item.answered:
            return "duplicate"
        if incoming.now_s >= item.expires_at:
            return "expired"
        return None

    def reply(self, incoming: ReplyInput) -> ReplyMatch:
        """Associate a reply with the exact active question, enforcing origin and claim."""
        with self._lock:
            item = self._load(incoming.home_id, incoming.conversation_id)
            if item is None:
                return ReplyMatch("unknown")
            reason = self._reject_reason(item, incoming)
            if reason is not None:
                return ReplyMatch(reason)
            if is_cancel_reply(incoming.text):
                item.cancelled = True
                self._save(item)
                return ReplyMatch(
                    "cancelled",
                    job_id=item.job_id,
                    value=incoming.text,
                    original_text=item.original_text,
                )
            if not is_valid_answer(incoming.text, item.options, item.original_text):
                return ReplyMatch(
                    "ambiguous",
                    job_id=item.job_id,
                    value=incoming.text,
                    original_text=item.original_text,
                )
            item.answered = True
            self._save(item)
            return ReplyMatch(
                "accepted",
                job_id=item.job_id,
                value=incoming.text,
                original_text=item.original_text,
            )

    def ask_and_deliver(
        self, item: Clarification, working_parts: tuple[str, ...], now_s: float
    ) -> Answer:
        """Persist a clarifying question and return the capability-adapted Answer."""
        self.ask(item)
        delivered = self.deliver_question(item.home_id, item.conversation_id, working_parts, now_s)
        if delivered is not None and delivered[1] is not None:
            return delivered[1]
        return Answer(
            format="homie.answer/1",
            request_id=item.question_id,
            status="ask",
            spoken="",
            shown="",
            language=item.language,
            conversation_id=item.conversation_id,
            question_id=item.question_id,
        )

    def cancel(self, home_id: str, conversation_id: str) -> bool:
        """Cancel the active question in ``conversation_id``."""
        item = self._load(home_id, conversation_id)
        if item is None:
            return False
        item.cancelled = True
        self._save(item)
        return True

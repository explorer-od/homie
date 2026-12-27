"""Delivery: fits an Answer to the patch's working parts and audience (DEL-1..4)."""

import unicodedata
from dataclasses import dataclass
from typing import Literal

from contracts.generated.homie_answer_1 import Answer

Signal = Literal["none", "ok", "ask", "error"]
LONG_LIST_LIMIT = 3
SPOKEN_LIST_LIMIT = 3
SPOKEN_MAX = 300  # homie.answer/1 spoken max_length


@dataclass(frozen=True)
class _ListWords:
    joiner: str
    more: str
    one: str
    many: str
    on_screen: str


_LIST_WORDS = {
    "en": _ListWords(
        joiner="and",
        more="{n} more",
        one="1 item.",
        many="{n} items.",
        on_screen="Shown on screen.",
    ),
    "hi": _ListWords(
        joiner="और",
        more="{n} अन्य",
        one="1 चीज़.",
        many="{n} चीज़ें.",
        on_screen="स्क्रीन पर दिखाया गया है.",
    ),
    "mr": _ListWords(
        joiner="आणि",
        more="आणखी {n}",
        one="1 गोष्ट.",
        many="{n} गोष्टी.",
        on_screen="स्क्रीनवर दाखवले आहे.",
    ),
}


def _words_for(language: str) -> _ListWords:
    """Wording for a language tag; a regional tag uses its language, others English."""
    return _LIST_WORDS.get(language.split("-", maxsplit=1)[0], _LIST_WORDS["en"])


@dataclass(frozen=True)
class DeliveryTarget:
    """Capabilities and sharing status of the target patch."""

    working_parts: tuple[str, ...]
    shared_patch: bool = True
    private_answer: bool = False
    shared_this_answer: bool = False


@dataclass(frozen=True)
class DeliveryResult:
    """Adapted answer for the patch plus optional private phone payload."""

    patch_answer: Answer
    phone_answer: Answer | None = None


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _signal_for(answer: Answer) -> Signal:
    if answer.status == "done":
        return "ok"
    if answer.status in {"ask", "unsupported"}:
        return "ask"
    return "error"


def _listing(lines: list[str], named: int, words: _ListWords) -> str:
    rest = len(lines) - named
    if rest:
        return f"{', '.join(lines[:named])} {words.joiner} {words.more.format(n=rest)}."
    if named == 1:
        return f"{lines[0]}."
    return f"{', '.join(lines[: named - 1])} {words.joiner} {lines[named - 1]}."


def _spoken_list(spoken: str, lines: list[str], language: str) -> str:
    """Append a bounded reading of the list that fits the spoken limit."""
    words = _words_for(language)
    for named in range(min(len(lines), SPOKEN_LIST_LIMIT), 0, -1):
        text = f"{spoken} {_listing(lines, named, words)}".strip()
        if len(text) <= SPOKEN_MAX:
            return text
    count = words.one if len(lines) == 1 else words.many.format(n=len(lines))
    text = f"{spoken} {count}".strip()
    return text if len(text) <= SPOKEN_MAX else spoken


def deliver(answer: Answer, target: DeliveryTarget) -> DeliveryResult:
    """Fit the answer to what this patch can do, and to who may hear it."""
    normalized = Answer(
        format="homie.answer/1",
        request_id=answer.request_id,
        status=answer.status,
        spoken=_nfc(answer.spoken),
        shown=_nfc(answer.shown),
        lines=[_nfc(line) for line in answer.lines],
        signal=answer.signal,
        receipt_id=answer.receipt_id,
        language=answer.language,
        waiting=answer.waiting,
    )
    # Something private isn't said aloud on a patch that others use.
    if target.private_answer and target.shared_patch and not target.shared_this_answer:
        stub = Answer(
            format="homie.answer/1",
            request_id=normalized.request_id,
            status=normalized.status,
            spoken="",
            shown="Sent to your phone.",
            lines=[],
            signal="ask",
            receipt_id=normalized.receipt_id,
            language=normalized.language,
            waiting=normalized.waiting,
        )
        return DeliveryResult(patch_answer=stub, phone_answer=normalized)

    parts = set(target.working_parts)
    has_screen = "screen" in parts
    has_speaker = "speaker" in parts
    has_signal = bool({"light", "buzzer"} & parts)

    spoken = normalized.spoken if has_speaker else ""
    shown = normalized.shown if has_screen else ""
    lines = list(normalized.lines) if has_screen else []
    if has_screen and len(lines) > LONG_LIST_LIMIT:
        spoken = _words_for(normalized.language).on_screen if has_speaker else ""
    if has_speaker and not has_screen and normalized.lines:
        spoken = _spoken_list(spoken, list(normalized.lines), normalized.language)
    signal: Signal = _signal_for(normalized) if has_signal else "none"

    fitted = Answer(
        format="homie.answer/1",
        request_id=normalized.request_id,
        status=normalized.status,
        spoken=spoken,
        shown=shown,
        lines=lines,
        signal=signal,
        receipt_id=normalized.receipt_id,
        language=normalized.language,
        waiting=normalized.waiting,
    )
    return DeliveryResult(patch_answer=fitted)

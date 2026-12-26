"""The words Homie itself answers with: for known phrases, and for what a job did (HAR-3)."""

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_item_1 import ItemAbilitiesItemPhrasesItem
from contracts.generated.homie_request_1 import Request
from harness.delivery.delivery import DeliveryTarget, deliver
from harness.runner.job_record import Step
from harness.runner.job_types import JobOutcome
from harness.runner.runner import RunResult

SHOWN_MAX = 2000  # homie.answer/1 shown max_length
LINES_MAX = 100  # homie.answer/1 lines max_length
LINE_MAX = 200  # homie.answer/1 lines item max_length
SPOKEN_MAX = 300  # homie.answer/1 spoken max_length
# Said instead of saving an entry too long to show; English when the language has none.
_TOO_LONG = {
    "en": "That is too long to save.",
    "hi": "यह सहेजने के लिए बहुत लंबा है.",
    "mr": "हे जतन करण्यासाठी खूप लांब आहे.",
}


def reply_text(phrase: ItemAbilitiesItemPhrasesItem, value: str, result: RunResult) -> str:
    """The reply of a known phrase that matches what happened."""
    if result.status != "done":
        template = phrase.reply_failed
    elif result.reason == "exists":
        template = phrase.reply_exists
    else:
        template = phrase.reply_done
    return template.replace("{entry}", value)


def fits(phrase: ItemAbilitiesItemPhrasesItem, value: str) -> bool:
    """Whether an entry can be shown as one list line and said in every reply it gets."""
    replies = (phrase.reply_done, phrase.reply_exists, phrase.reply_failed)
    longest = max(len(reply.replace("{entry}", value)) for reply in replies)
    return len(value) <= LINE_MAX and longest <= SPOKEN_MAX


def shown_line(value: str) -> str:
    """Cut a stored value longer than one list line, so a list from older data still shows."""
    return value if len(value) <= LINE_MAX else value[: LINE_MAX - 1] + "\u2026"


def too_long(request: Request, target: DeliveryTarget) -> Answer:
    """The answer for an entry too long to show."""
    language = request.language.split("-", maxsplit=1)[0]
    text = _TOO_LONG.get(language, _TOO_LONG["en"])
    raw = Answer(
        format="homie.answer/1",
        request_id=request.request_id,
        status="failed",
        spoken=text,
        shown=text,
        language=request.language,
    )
    return deliver(raw, target).patch_answer


_JOB_WORDS = {
    "waiting": {
        "en": "I need a yes on the approving phone.",
        "hi": "इसके लिए मंज़ूरी वाले फ़ोन पर हाँ चाहिए.",
        "mr": "यासाठी मंजुरीच्या फोनवर होकार हवा आहे.",
    },
    "done": {"en": "Done.", "hi": "हो गया.", "mr": "झाले."},
    "limit": {
        "en": "I reached a limit. This is what I managed.",
        "hi": "मैं सीमा तक पहुँच गया. इतना हो पाया.",
        "mr": "मी मर्यादेपर्यंत पोहोचलो. एवढे झाले.",
    },
    "failed": {
        "en": "I couldn't work that out.",
        "hi": "मैं यह नहीं कर पाया.",
        "mr": "मला हे जमले नाही.",
    },
    "uncertain": {
        "en": "I'm not sure that happened. Please check before asking again.",
        "hi": "पक्का नहीं कि यह हुआ. दोबारा कहने से पहले जाँच लें.",
        "mr": "हे झाले की नाही नक्की नाही. पुन्हा सांगण्याआधी तपासा.",
    },
    "busy": {
        "en": "I'm still working on that.",
        "hi": "मैं अभी इस पर काम कर रहा हूँ.",
        "mr": "मी अजून यावर काम करत आहे.",
    },
    "undone": {"en": "Undone.", "hi": "वापस ले लिया.", "mr": "मागे घेतले."},
    "kept": {
        "en": "I couldn't undo all of it.",
        "hi": "सब कुछ वापस नहीं हो सका.",
        "mr": "सगळे मागे घेता आले नाही.",
    },
}


def phrase_answer(
    request: Request, phrase: ItemAbilitiesItemPhrasesItem, value: str, result: RunResult
) -> Answer:
    """The answer to a known phrase."""
    text = reply_text(phrase, value, result)
    return Answer(
        format="homie.answer/1",
        request_id=request.request_id,
        status="done" if result.status == "done" else "failed",
        spoken=text,
        shown=text,
        lines=[shown_line(line) for line in result.lines],
        receipt_id=result.receipt_id,
        language=request.language,
    )


def plain(request_id: str, language: str, status: str, text: str) -> Answer:
    """An answer that is only a sentence."""
    return Answer.model_validate(
        {
            "format": "homie.answer/1",
            "request_id": request_id,
            "status": status,
            "spoken": text[:SPOKEN_MAX],
            "shown": text[:SHOWN_MAX],
            "language": language,
        }
    )


def _words(key: str, language: str) -> str:
    words = _JOB_WORDS[key]
    return words.get(language.split("-", maxsplit=1)[0], words["en"])


def _line(step: Step) -> str:
    mark = {"done": "✓", "uncertain": "?"}.get(step.status, "✗")
    return shown_line(f"{mark} {step.value or step.ability_id}")


def _status(outcome: JobOutcome) -> str:
    """Say done only when nothing failed, is unknown or was all refused."""
    if outcome.status == "waiting":
        return "ask"
    statuses = {step.status for step in outcome.steps}
    if outcome.status in ("limit", "failed") or statuses & {"failed", "uncertain"}:
        return "failed"
    return "refused" if statuses == {"refused"} else "done"


def job_answer(outcome: JobOutcome, request_id: str) -> Answer:
    """Answer for a job: the engine's words, and Homie's own lines of what really happened."""
    words = {
        "waiting": _words("waiting", outcome.language),
        "busy": _words("busy", outcome.language),
        "failed": _words("failed", outcome.language),
        "limit": _words("limit", outcome.language),
        "finished": outcome.text or _words("done", outcome.language),
    }
    status = "ask" if outcome.status == "busy" else _status(outcome)
    said = words[outcome.status]
    if outcome.status not in ("waiting", "busy"):
        # What the model says never overrides what Homie knows, or does not know.
        if any(step.status == "uncertain" for step in outcome.steps):
            said = _words("uncertain", outcome.language)
        elif not (outcome.text or outcome.steps) and status == "done":
            status, said = "failed", _words("failed", outcome.language)
    answer = plain(request_id, outcome.language, status, said)
    told = [_line(s) for s in outcome.steps if s.changes or s.status != "done"]
    return answer.model_copy(
        update={
            "lines": told[:LINES_MAX],
            "waiting": outcome.status == "waiting",
        }
    )


def undo_answer(request: Request, kept: list[str]) -> Answer:
    """Say what was taken back, and name what could not be."""
    key = "kept" if kept else "undone"
    status = "failed" if kept else "done"
    answer = plain(request.request_id, request.language, status, _words(key, request.language))
    return answer.model_copy(update={"lines": [shown_line(name) for name in kept][:LINES_MAX]})

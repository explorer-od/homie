"""The words Homie itself answers with: for known phrases, and for what a job did (HAR-3)."""

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_item_1 import ItemAbilitiesItemPhrasesItem
from contracts.generated.homie_request_1 import Request
from harness.app.fixed_replies import TOO_LONG, UNDONE, fixed_reply
from harness.app.list_reply import LINE_MAX, fit_list, shown_line
from harness.delivery.delivery import DeliveryTarget, deliver
from harness.runner.job_record import Step
from harness.runner.job_types import JobOutcome
from harness.runner.runner import RunResult

SHOWN_MAX = 2000  # homie.answer/1 shown max_length
LINES_MAX = 100  # homie.answer/1 lines max_length
SPOKEN_MAX = 300  # homie.answer/1 spoken max_length


def reply_text(
    phrase: ItemAbilitiesItemPhrasesItem, value: str, result: RunResult, language: str
) -> str:
    """The reply of a known phrase that matches what happened."""
    if result.status == "done" and result.reason == "undone":
        return fixed_reply(UNDONE, language)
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


def too_long(request: Request, target: DeliveryTarget) -> Answer:
    """The answer for an entry too long to show."""
    text = fixed_reply(TOO_LONG, request.language)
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
    "partial": {
        "en": "I couldn't finish, but the marked steps were completed.",
        "hi": "पूरा नहीं हो सका, लेकिन चिह्नित काम हो गए.",
        "mr": "पूर्ण झाले नाही, पण चिन्हांकित कामे झाली आहेत.",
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
    "reused": {
        "en": "I already had that request number with other words.",
        "hi": "यह अनुरोध संख्या पहले दूसरे शब्दों के साथ आ चुकी है.",
        "mr": "हा विनंती क्रमांक आधी वेगळ्या शब्दांसह आला आहे.",
    },
    "cancelled": {"en": "Cancelled.", "hi": "रद्द कर दिया.", "mr": "रद्द केले."},
    "undone": {"en": "Undone.", "hi": "वापस ले लिया.", "mr": "मागे घेतले."},
    "nothing_to_undo": {
        "en": "Nothing to undo.",
        "hi": "वापस लेने के लिए कुछ नहीं है.",
        "mr": "मागे घेण्यासारखे काहीही नाही.",
    },
    "kept": {
        "en": "I couldn't undo all of it.",
        "hi": "सब कुछ वापस नहीं हो सका.",
        "mr": "सगळे मागे घेता आले नाही.",
    },
}


def phrase_answer(
    request: Request,
    phrase: ItemAbilitiesItemPhrasesItem,
    value: str,
    result: RunResult,
    parts: tuple[str, ...],
) -> Answer:
    """The answer to a known phrase, a long list fitted to the patch that asked."""
    text = reply_text(phrase, value, result, request.language)
    spoken, lines = fit_list(text, result.lines, request.language, parts)
    return Answer(
        format="homie.answer/1",
        request_id=request.request_id,
        status="done" if result.status == "done" else "failed",
        spoken=spoken,
        shown=text,
        lines=lines,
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
    if outcome.status == "reused":
        return plain(request_id, outcome.language, "refused", _words("reused", outcome.language))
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
        elif outcome.status == "failed" and any(
            step.changes and step.status == "done" for step in outcome.steps
        ):
            said = _words("partial", outcome.language)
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


def cancel_answer(request: Request, outcome: JobOutcome) -> Answer:
    """Say the question is closed, and show what had already been done."""
    said = plain(
        request.request_id, request.language, "done", _words("cancelled", request.language)
    )
    return said.model_copy(update={"lines": job_answer(outcome, request.request_id).lines})


def unsure_answer(request: Request) -> Answer:
    """A change whose reply never came may have been made: say that nobody knows."""
    text = _words("uncertain", request.language)
    return plain(request.request_id, request.language, "failed", text)


def undo_answer(request: Request, kept: list[str], *, undone: int = 1) -> Answer:
    """Say what was taken back, and name what could not be."""
    if kept:
        key, status = "kept", "failed"
    elif undone == 0:
        key, status = "nothing_to_undo", "done"
    else:
        key, status = "undone", "done"
    answer = plain(request.request_id, request.language, status, _words(key, request.language))
    return answer.model_copy(update={"lines": [shown_line(name) for name in kept][:LINES_MAX]})

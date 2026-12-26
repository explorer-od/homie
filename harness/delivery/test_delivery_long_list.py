"""Tests for harness/delivery: the long-list cue in each slice language (DEL-2, DEL-3)."""

from contracts.generated.homie_answer_1 import Answer
from harness.delivery.delivery import DeliveryTarget, deliver

# The spoken cue for a long list on a patch with a screen, per answer language.
ON_SCREEN = {
    "en": "Shown on screen.",
    "hi": "स्क्रीन पर दिखाया गया है.",
    "mr": "स्क्रीनवर दाखवले आहे.",
    "hi-IN": "स्क्रीन पर दिखाया गया है.",
    "mr-IN": "स्क्रीनवर दाखवले आहे.",
    "fr": "Shown on screen.",
}


def _long_list(language: str) -> Answer:
    lines = [f"वस्तु-{i}" for i in range(12)]
    return Answer(
        format="homie.answer/1",
        request_id="r9",
        status="done",
        spoken=", ".join(lines),
        shown="सूची",
        lines=lines,
        signal="ok",
        language=language,
    )


def test_del3_long_list_cue_is_spoken_in_the_answers_language() -> None:
    target = DeliveryTarget(working_parts=("speaker", "screen"))
    for language, cue in ON_SCREEN.items():
        answer = _long_list(language)
        out = deliver(answer, target).patch_answer
        assert out.spoken == cue, language
        assert out.lines == answer.lines, language
        assert out.shown == answer.shown, language

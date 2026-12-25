"""Tests for harness/delivery (DEL-1 through DEL-4)."""

import unicodedata

from contracts.generated.homie_answer_1 import Answer
from harness.delivery.delivery import DeliveryTarget, deliver

SECRET = "PRIVATE_DOCTOR_NOTE_8821"


def test_del1_no_private_word_reaches_shared_patch_unless_shared() -> None:
    private_ans = Answer(
        format="homie.answer/1",
        request_id="r1",
        status="done",
        spoken=SECRET,
        shown=SECRET,
        lines=[SECRET],
        signal="ok",
    )
    res = deliver(
        private_ans,
        DeliveryTarget(
            working_parts=("speaker", "screen", "light"), shared_patch=True, private_answer=True
        ),
    )
    assert SECRET not in res.patch_answer.spoken
    assert SECRET not in res.patch_answer.shown
    assert res.patch_answer.lines == []
    assert res.phone_answer is not None
    assert SECRET in res.phone_answer.shown

    allowed = deliver(
        private_ans,
        DeliveryTarget(
            working_parts=("speaker", "screen"),
            shared_patch=True,
            private_answer=True,
            shared_this_answer=True,
        ),
    )
    assert SECRET in allowed.patch_answer.shown
    assert allowed.phone_answer is None


def test_del2_every_mix_of_parts_gets_an_answer() -> None:
    base = Answer(
        format="homie.answer/1",
        request_id="r2",
        status="done",
        spoken="Saved.",
        shown="Saved item.",
        signal="none",
    )
    # Light-only patch gets a non-none signal and no spoken/shown text.
    light_only = deliver(base, DeliveryTarget(working_parts=("light",))).patch_answer
    assert light_only.signal == "ok"
    assert light_only.spoken == ""
    assert light_only.shown == ""

    # Speaker-only patch gets spoken text, no shown/lines.
    speaker_only = deliver(base, DeliveryTarget(working_parts=("speaker",))).patch_answer
    assert speaker_only.spoken == "Saved."
    assert speaker_only.shown == ""

    # Screen-only patch gets shown text, no spoken text.
    screen_only = deliver(base, DeliveryTarget(working_parts=("screen",))).patch_answer
    assert screen_only.shown == "Saved item."
    assert screen_only.spoken == ""

    # Failed status maps to error signal; ask status maps to ask signal.
    failed = Answer(format="homie.answer/1", request_id="r3", status="failed", spoken="Err")
    assert deliver(failed, DeliveryTarget(working_parts=("buzzer",))).patch_answer.signal == "error"
    ask = Answer(format="homie.answer/1", request_id="r4", status="ask", spoken="Which?")
    assert deliver(ask, DeliveryTarget(working_parts=("light",))).patch_answer.signal == "ask"


def test_del3_long_lists_are_shown_not_read_out_when_screen_exists() -> None:
    long_list = [f"item-{i}" for i in range(12)]
    ans = Answer(
        format="homie.answer/1",
        request_id="r5",
        status="done",
        spoken=", ".join(long_list),
        shown="List",
        lines=long_list,
    )
    both = deliver(ans, DeliveryTarget(working_parts=("speaker", "screen"))).patch_answer
    assert both.lines == long_list
    assert "item-11" not in both.spoken
    assert both.spoken == "Shown on screen."


def test_del4_marathi_and_hindi_text_preserves_nfc_joining() -> None:
    decomposed = unicodedata.normalize("NFD", "शॅम्पू यादीत जोडले.")
    ans = Answer(
        format="homie.answer/1",
        request_id="r6",
        status="done",
        spoken=decomposed,
        shown=decomposed,
        lines=[decomposed],
        language="mr",
    )
    out = deliver(ans, DeliveryTarget(working_parts=("speaker", "screen"))).patch_answer
    expected = unicodedata.normalize("NFC", decomposed)
    assert out.shown == expected
    assert out.spoken == expected
    assert out.lines == [expected]

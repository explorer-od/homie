"""Tests for harness/delivery (DEL-1 through DEL-4)."""

import unicodedata

from contracts.generated.homie_answer_1 import Answer
from harness.delivery.delivery import DeliveryTarget, deliver

PRIVATE_WORD = "PRIVATE_DOCTOR_NOTE_8821"
SECRET = PRIVATE_WORD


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


# Show-list replies in the three slice languages, with invented entries.
SHOW_LIST = {
    "en": ("Here is the list.", ["Shampoo", "Soap", "Toothpaste", "Rice", "Tea"], "and", "more"),
    "hi": ("यह रही सूची.", ["शैम्पू", "साबुन", "टूथपेस्ट", "चावल", "चाय"], "और", "अन्य"),
    "mr": ("ही यादी आहे.", ["शॅम्पू", "साबण", "टूथपेस्ट", "तांदूळ", "चहा"], "आणि", "आणखी"),
}


def _show_list(language: str, lines: list[str], spoken: str | None = None) -> Answer:
    reply = SHOW_LIST[language][0]
    return Answer(
        format="homie.answer/1",
        request_id="r7",
        status="done",
        spoken=reply if spoken is None else spoken,
        shown=reply,
        lines=lines,
        signal="ok",
        language=language,
    )


def _spoken_at(answer: Answer, parts: tuple[str, ...]) -> str:
    return deliver(answer, DeliveryTarget(working_parts=parts)).patch_answer.spoken


def test_del2_speaker_without_screen_reads_bounded_list_in_each_language() -> None:
    for language, (reply, entries, joiner, more) in SHOW_LIST.items():
        for parts in (("speaker",), ("speaker", "light")):
            # Empty list: nothing to read, the reply is spoken unchanged.
            assert _spoken_at(_show_list(language, []), parts) == reply
            # Short lists are read in full.
            assert _spoken_at(_show_list(language, entries[:1]), parts) == f"{reply} {entries[0]}."
            two = _spoken_at(_show_list(language, entries[:2]), parts)
            assert two == f"{reply} {entries[0]} {joiner} {entries[1]}."
            three = _spoken_at(_show_list(language, entries[:3]), parts)
            assert three == f"{reply} {entries[0]}, {entries[1]} {joiner} {entries[2]}."
            # A long list reads the first three, then how many more.
            long_list = _spoken_at(_show_list(language, entries), parts)
            if language == "en":
                tail = "2 more"
            elif language == "hi":
                tail = f"2 {more}"
            else:
                tail = f"{more} 2"
            assert long_list == f"{reply} {', '.join(entries[:3])} {joiner} {tail}."
            assert entries[3] not in long_list
            assert entries[4] not in long_list


def test_del2_spoken_list_stays_within_the_spoken_limit() -> None:
    # Long entries: only as many as fit are read, the rest are counted.
    wide = [f"{chr(65 + i)}" * 140 for i in range(5)]
    spoken = _spoken_at(_show_list("en", wide), ("speaker",))
    assert spoken == f"Here is the list. {wide[0]} and 4 more."

    # No entry fits at all: the count alone is read.
    huge = ["X" * 200]
    one = _spoken_at(_show_list("en", huge, spoken="R" * 250), ("speaker",))
    assert one == "R" * 250 + " 1 item."
    many = _spoken_at(_show_list("mr", huge * 4, spoken="R" * 250), ("speaker",))
    assert many == "R" * 250 + " 4 गोष्टी."
    hindi = _spoken_at(_show_list("hi", huge * 2, spoken="R" * 250), ("speaker",))
    assert hindi == "R" * 250 + " 2 चीज़ें."

    # Not even the count fits: the reply is kept as it is.
    full = _spoken_at(_show_list("en", huge, spoken="R" * 299), ("speaker",))
    assert full == "R" * 299

    # A regional tag reads with its language's words.
    tagged = _show_list("hi", ["चाय", "चावल"]).model_copy(update={"language": "hi-IN"})
    assert _spoken_at(tagged, ("speaker",)) == "यह रही सूची. चाय और चावल."


def test_del1_private_list_lines_never_spoken_on_a_shared_patch() -> None:
    private = Answer(
        format="homie.answer/1",
        request_id="r8",
        status="done",
        spoken="Here is the list.",
        shown="Here is the list.",
        lines=[SECRET, "Soap"],
        signal="ok",
    )
    for parts in (("speaker",), ("speaker", "light")):
        kept = deliver(
            private, DeliveryTarget(working_parts=parts, shared_patch=True, private_answer=True)
        )
        assert SECRET not in kept.patch_answer.spoken
        assert SECRET not in kept.patch_answer.shown
        assert kept.patch_answer.lines == []
        assert kept.phone_answer is not None
        assert SECRET in kept.phone_answer.lines

        shared = deliver(
            private,
            DeliveryTarget(
                working_parts=parts,
                shared_patch=True,
                private_answer=True,
                shared_this_answer=True,
            ),
        ).patch_answer
        assert shared.spoken == f"Here is the list. {SECRET} and Soap."

        own = deliver(
            private,
            DeliveryTarget(working_parts=parts, shared_patch=False, private_answer=True),
        ).patch_answer
        assert own.spoken == f"Here is the list. {SECRET} and Soap."

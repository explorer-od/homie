"""Tests for harness/delivery: private words at every kind of patch (DEL-1)."""

from dataclasses import fields
from itertools import combinations

import pytest

from contracts.generated.homie_answer_1 import Answer
from harness.delivery.delivery import DeliveryResult, DeliveryTarget, deliver

MARKER = "PRIVATE_MARKER_4417"

# Every output part the delivery code knows about.
PARTS = ("screen", "speaker", "light", "buzzer")
EVERY_MIX = [mix for size in range(len(PARTS) + 1) for mix in combinations(PARTS, size)]

# A short list and one long enough to be shown rather than read out.
LIST_SIZES = (1, 5)


def _private_answer(size: int) -> Answer:
    return Answer(
        format="homie.answer/1",
        request_id="r-private",
        status="done",
        spoken=f"Your note says {MARKER}.",
        shown=f"Note: {MARKER}",
        lines=[f"{MARKER} entry {i}" for i in range(size)],
        signal="ok",
        receipt_id="receipt-private",
    )


def _exposed_fields(result: DeliveryResult) -> set[str]:
    return {field.name for field in fields(result)}


@pytest.mark.parametrize("size", LIST_SIZES)
@pytest.mark.parametrize("parts", EVERY_MIX)
def test_del1_private_marker_never_reaches_a_shared_patch(
    parts: tuple[str, ...], size: int
) -> None:
    answer = _private_answer(size)
    result = deliver(
        answer,
        DeliveryTarget(working_parts=parts, shared_patch=True, private_answer=True),
    )
    # The result exposes only the patch answer and the private phone payload.
    assert _exposed_fields(result) == {"patch_answer", "phone_answer"}
    assert MARKER not in result.patch_answer.model_dump_json()
    # The private words go to the phone, unchanged.
    assert result.phone_answer is not None
    assert result.phone_answer.spoken == answer.spoken
    assert result.phone_answer.shown == answer.shown
    assert result.phone_answer.lines == answer.lines


@pytest.mark.parametrize("size", LIST_SIZES)
@pytest.mark.parametrize("parts", EVERY_MIX)
def test_del1_private_marker_may_reach_a_shared_patch_when_this_answer_was_shared(
    parts: tuple[str, ...], size: int
) -> None:
    answer = _private_answer(size)
    result = deliver(
        answer,
        DeliveryTarget(
            working_parts=parts,
            shared_patch=True,
            private_answer=True,
            shared_this_answer=True,
        ),
    )
    # Only a patch with words (a screen or a speaker) can carry the marker.
    has_words = "screen" in parts or "speaker" in parts
    assert (MARKER in result.patch_answer.model_dump_json()) == has_words
    assert result.phone_answer is None

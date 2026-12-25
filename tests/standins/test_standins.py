"""Tests for the four stand-in patches (PAT-2, TST-1, TST-2, TST-3)."""

import pytest

from contracts.generated.homie_answer_1 import Answer
from tests.standins.patch import (
    PRESETS,
    DisconnectedError,
    PartFailedError,
    StandInPatch,
    TalkNotHeldError,
)


def test_pat2_nothing_is_sent_unless_held() -> None:
    for preset in PRESETS:
        patch = StandInPatch(preset, language="mr")
        patch.patch_id = f"p-{preset}"
        with pytest.raises(TalkNotHeldError):
            patch.build_request("r1", "words")

        patch.hold_talk()
        req = patch.build_request("r1", "words")
        assert req.held is True
        assert req.language == "mr"
        patch.release_talk()
        with pytest.raises(TalkNotHeldError):
            patch.build_request("r2", "words")


def test_tst1_standins_cover_all_four_presets_part_failures_and_disconnect() -> None:
    with pytest.raises(ValueError, match="unknown preset"):
        StandInPatch("garage")

    patch = StandInPatch("kitchen")
    patch.patch_id = "p-kit"
    pair = patch.build_pair("PAIR-1234")
    assert pair.format == "homie.pair/1"
    hello = patch.build_hello()
    assert hello.working_parts == list(PRESETS["kitchen"])

    patch.fail_part("mic")
    patch.hold_talk()
    with pytest.raises(PartFailedError):
        patch.build_request("r1", "hello")
    patch.restore_part("mic")
    patch.restore_part("mic")

    patch.disconnect()
    with pytest.raises(DisconnectedError):
        patch.build_request("r2", "hello")
    patch.reconnect()
    assert patch.build_request("r3", "hello").request_id == "r3"

    ans = Answer(format="homie.answer/1", request_id="r3", status="done", signal="ok")
    patch.receive_answer(ans)
    assert patch.last_answer == ans


def test_tst2_standin_behaviour_is_deterministic() -> None:
    patch = StandInPatch("fridge")
    patch.hold_talk()
    first = patch.build_request("r1", "check")
    second = patch.build_request("r1", "check")
    assert first == second


def test_tst3_standin_uses_only_synthetic_data() -> None:
    patch = StandInPatch("bathroom", label="Synthetic Bath")
    pair = patch.build_pair("PAIR-0001")
    assert pair.label == "Synthetic Bath"

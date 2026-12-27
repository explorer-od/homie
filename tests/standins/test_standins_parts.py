"""Stand-in parts can fail and come back, but only the preset's own parts (PAT-2, R10)."""

import pytest

from tests.standins.patch import PRESETS, StandInPatch


def test_pat2_r10_restoring_a_part_the_preset_never_had_is_refused() -> None:
    bath = StandInPatch("bathroom")
    with pytest.raises(ValueError, match="bathroom has no screen"):
        bath.restore_part("screen")
    assert bath.build_hello().working_parts == ["mic", "speaker", "light"]

    fridge = StandInPatch("fridge")
    fridge.fail_part("mic")
    with pytest.raises(ValueError, match="fridge has no speaker"):
        fridge.restore_part("speaker")
    assert fridge.build_hello().working_parts == ["screen", "light", "button"]


def test_pat2_r10_failing_and_restoring_twice_lists_each_presets_parts_in_order() -> None:
    for preset, parts in PRESETS.items():
        for part in parts:
            patch = StandInPatch(preset)
            patch.fail_part(part)
            patch.fail_part(part)
            assert patch.build_hello().working_parts == [p for p in parts if p != part]
            patch.restore_part(part)
            patch.restore_part(part)
            assert patch.build_hello().working_parts == list(parts), (preset, part)

        patch = StandInPatch(preset)
        for part in parts:
            patch.fail_part(part)
        assert patch.build_hello().working_parts == []
        for part in reversed(parts):
            patch.restore_part(part)
            patch.restore_part(part)
        assert patch.build_hello().working_parts == list(parts), preset

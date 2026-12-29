"""Settings enforce wire limits before they reach storage (CON-2, 015 R2)."""

import pytest
from pydantic import ValidationError

from contracts.generated.homie_preferences_1 import Preferences


@pytest.mark.proves("CON-2", kind="very much")
def test_con2_accept_exact_settings_limits_and_refuse_one_more() -> None:
    choices = [{"slot": str(i), "reference": "r"} for i in range(32)]
    choices[0] = {"slot": "s" * 64, "reference": "r" * 64}
    valid = {
        "format": "homie.preferences/1",
        "revision": 0,
        "language": "abc-1234",
        "outputs": ["screen", "speaker"],
        "bindings": choices,
        "session_seconds": 3600,
    }
    assert Preferences.model_validate(valid).model_dump() == valid
    for field, too_much in (
        ("bindings", [*choices, {"slot": "more", "reference": "r"}]),
        ("outputs", ["speaker", "screen", "speaker"]),
        ("session_seconds", 3601),
    ):
        with pytest.raises(ValidationError, match=field):
            Preferences.model_validate({**valid, field: too_much})
    for field in ("slot", "reference"):
        with pytest.raises(ValidationError, match=field):
            Preferences.model_validate({**valid, "bindings": [{**choices[0], field: "x" * 65}]})

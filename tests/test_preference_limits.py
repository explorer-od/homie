"""Settings enforce wire limits before they reach storage (CON-2, 015 R2)."""

import json
import subprocess
import sys
from pathlib import Path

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
        "emergency_number": "1" * 32,
    }
    assert Preferences.model_validate(valid).model_dump() == valid
    for field, too_much in (
        ("bindings", [*choices, {"slot": "more", "reference": "r"}]),
        ("outputs", ["speaker", "screen", "speaker"]),
        ("session_seconds", 3601),
        ("emergency_number", "1" * 33),
    ):
        with pytest.raises(ValidationError, match=field):
            Preferences.model_validate({**valid, field: too_much})
    for field in ("slot", "reference"):
        with pytest.raises(ValidationError, match=field):
            Preferences.model_validate({**valid, "bindings": [{**choices[0], field: "x" * 65}]})


def test_gen1_a_fresh_client_sees_the_wire_limits_at_import() -> None:
    """Compiled field declarations run at import, before ordinary pytest calls are traced."""
    command = (
        "import json; from contracts.generated.homie_preferences_1 import Preferences; "
        "print(json.dumps(Preferences.model_json_schema()))"
    )
    output = subprocess.run(
        [sys.executable, "-c", command], capture_output=True, text=True, timeout=15, check=True
    )
    schema = json.loads(output.stdout)
    properties = schema["properties"]
    binding = schema["$defs"]["PreferencesBindingsItem"]["properties"]
    source = (
        Path(__file__).resolve().parents[1] / "contracts/schemas/homie.preferences.1.schema.json"
    )
    original = json.loads(source.read_text())["properties"]
    assert properties["language"]["maxLength"] == original["language"]["maxLength"]
    for field in ("bindings", "outputs"):
        assert properties[field]["maxItems"] == original[field]["maxItems"]
    for field, spec in original["bindings"]["items"]["properties"].items():
        assert binding[field]["maxLength"] == spec["maxLength"]

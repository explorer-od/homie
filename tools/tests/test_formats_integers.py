"""Integer coercion and strict rejection checks for generated contract models (GEN-1)."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from tools.tests.test_formats import INTEGER, loaded, schema


def test_tol1_integer_accepts_integral_float_and_rejects_fractions_bools_and_strings(
    tmp_path: Path,
) -> None:
    fixed = {"type": "integer", "description": "F", "const": 1}
    choices = {"type": "integer", "description": "E", "enum": [0, 1, 2]}
    model = loaded(tmp_path, schema(value=INTEGER, fixed=fixed, choices=choices))

    parsed = model.model_validate({"value": 2.0, "fixed": 1.0, "choices": 0.0})
    assert (parsed.value, parsed.fixed, parsed.choices) == (2, 1, 0)
    assert type(parsed.value) is int
    parsed_json = model.model_validate_json('{"value": 1.0, "fixed": 1.0, "choices": 2.0}')
    assert (parsed_json.value, parsed_json.fixed, parsed_json.choices) == (1, 1, 2)

    for bad in (1.5, True, False, "1", float("inf"), float("nan"), 3.0, 0.0):
        with pytest.raises(ValidationError):
            model.model_validate({"value": bad, "fixed": 1, "choices": 1})
    for bad_fixed in (True, False, 1.5, "1", 2.0):
        with pytest.raises(ValidationError):
            model.model_validate({"value": 1, "fixed": bad_fixed, "choices": 1})
    for bad_choice in (True, False, 1.5, "1", 3.0):
        with pytest.raises(ValidationError):
            model.model_validate({"value": 1, "fixed": 1, "choices": bad_choice})

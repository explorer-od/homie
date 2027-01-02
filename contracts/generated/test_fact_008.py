"""Contract tests for homie.fact/1 (Spec 008 T01, R3, R4, R5, R7, CON-3)."""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from contracts.generated.homie_fact_1 import Fact

SCHEMA_PATH = (
    Path(__file__).resolve().parents[2] / "contracts" / "schemas" / "homie.fact.1.schema.json"
)
_MAX_TEXT = 200


def _valid_payload() -> dict[str, Any]:
    return {
        "format": "homie.fact/1",
        "fact_id": "fact-001",
        "owner_scope": "shared",
        "owners": ["asha", "ravi"],
        "text": "We buy the 1 litre shampoo",
        "created_at": 1_700_000_000,
        "source_patch_id": "patch-kitchen",
        "from_outside": False,
    }


def test_gen1_008_fact_schema_and_model_round_trip_and_preserve_unknown_fields() -> None:
    """008 T01: valid homie.fact/1 validates against schema properties, model, and CON-3."""
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert schema["$id"] == "homie.fact/1"
    assert schema["properties"]["text"]["maxLength"] == _MAX_TEXT

    with_extra = {**_valid_payload(), "future_note": "kept"}
    parsed = Fact.model_validate(with_extra)
    assert parsed.format == "homie.fact/1"
    assert parsed.text == "We buy the 1 litre shampoo"
    assert parsed.model_dump()["future_note"] == "kept"

    minimal = {
        "format": "homie.fact/1",
        "fact_id": "fact-002",
        "owner_scope": "personal",
        "owners": ["asha"],
        "text": "Prefers green tea",
        "created_at": 1_700_000_001,
    }
    m = Fact.model_validate(minimal)
    assert (m.source_patch_id, m.from_outside) == ("", False)


def test_gen1_008_fact_enforces_200_char_limit_scope_enum_and_required_fields() -> None:
    """008 T01: rejects >200-char text, empty text, invalid scope, and negative timestamps."""
    at_cap = {**_valid_payload(), "text": "a" * _MAX_TEXT}
    assert len(Fact.model_validate(at_cap).text) == _MAX_TEXT

    for bad in (
        {**_valid_payload(), "text": "a" * (_MAX_TEXT + 1)},
        {**_valid_payload(), "text": ""},
        {**_valid_payload(), "owner_scope": "global"},
        {**_valid_payload(), "created_at": -1},
        {**_valid_payload(), "fact_id": ""},
    ):
        with pytest.raises(ValidationError):
            Fact.model_validate(bad)


def test_gen1_008_fact_rejects_empty_owners() -> None:
    """008 T01: owners list must have at least one verified owner."""
    with pytest.raises(ValidationError):
        Fact.model_validate({**_valid_payload(), "owners": []})

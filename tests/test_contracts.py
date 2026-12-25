"""Contract schema, example, and round-trip tests (CON-2, CON-3, SCH-2, EXA-1)."""

import json
from pathlib import Path
from typing import Any, cast

import pytest
from pydantic import ValidationError

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "contracts" / "schemas"
EXAMPLES = ROOT / "contracts" / "examples"

MODELS: dict[str, Any] = {
    "homie.pair.1": Pair,
    "homie.hello.1": Hello,
    "homie.request.1": Request,
    "homie.answer.1": Answer,
    "homie.item.1": Item,
}

INBOUND = ("homie.pair.1", "homie.hello.1", "homie.request.1")
FORBIDDEN_FIELDS = {
    "home",
    "home_id",
    "household",
    "household_id",
    "actor",
    "actor_id",
    "person",
    "person_id",
    "user",
    "user_id",
    "grant",
    "grants",
    "permission",
    "permissions",
    "role",
}


def _property_names(node: dict[str, Any]) -> set[str]:
    names: set[str] = set()
    props = node.get("properties")
    if isinstance(props, dict):
        for key, child in cast("dict[str, Any]", props).items():
            names.add(key)
            if isinstance(child, dict):
                names |= _property_names(cast("dict[str, Any]", child))
    items = node.get("items")
    if isinstance(items, dict):
        names |= _property_names(cast("dict[str, Any]", items))
    return names


MIN_INVALID = 3


def test_con2_every_format_has_one_valid_and_three_invalid_examples() -> None:
    for fmt in MODELS:
        schema_path = SCHEMAS / f"{fmt}.schema.json"
        assert schema_path.is_file(), f"missing schema {schema_path}"
        folder = EXAMPLES / fmt
        valids = sorted(folder.glob("valid-*.json"))
        invalids = sorted(folder.glob("invalid-*.json"))
        assert len(valids) >= 1, f"{fmt} needs at least 1 valid example"
        assert len(invalids) >= MIN_INVALID, f"{fmt} needs at least {MIN_INVALID} invalid examples"


def test_exa1_each_sample_passes_or_fails_as_named() -> None:
    for fmt, model in MODELS.items():
        folder = EXAMPLES / fmt
        valids = sorted(folder.glob("valid-*.json"))
        invalids = sorted(folder.glob("invalid-*.json"))
        assert valids, f"{fmt} valid examples missing"
        assert invalids, f"{fmt} invalid examples missing"
        for path in valids:
            data = json.loads(path.read_text())
            parsed = model.model_validate(data)
            assert parsed is not None
        for path in invalids:
            data = json.loads(path.read_text())
            reason = path.stem.removeprefix("invalid-").replace("-", "_")
            with pytest.raises(ValidationError) as exc_info:
                model.model_validate(data)
            errors = exc_info.value.errors()
            locations = {str(part) for err in errors for part in err["loc"]}
            types = {err["type"] for err in errors}
            tokens = {t for t in reason.split("_") if t}
            matched = any(t in loc for t in tokens for loc in locations) or any(
                t in et for t in tokens for et in types
            )
            assert matched, f"{path.name}: error {errors} did not match reason {reason!r}"


def test_con3_unknown_fields_are_kept() -> None:
    for fmt, model in MODELS.items():
        valids = sorted((EXAMPLES / fmt).glob("valid-*.json"))
        assert valids, f"{fmt} has no valid examples"
        data = json.loads(valids[0].read_text())
        with_extra = {**data, "future_note": "keep_me"}
        dumped = model.model_validate(with_extra).model_dump(exclude_unset=True)
        assert dumped["future_note"] == "keep_me"


def test_sch2_no_request_chooses_home_person_or_permission() -> None:
    for fmt in INBOUND:
        schema_path = SCHEMAS / f"{fmt}.schema.json"
        assert schema_path.is_file(), f"missing schema {schema_path}"
        schema = json.loads(schema_path.read_text())
        overlap = _property_names(schema) & FORBIDDEN_FIELDS
        assert not overlap, f"{fmt} contains forbidden identity/permission fields: {overlap}"

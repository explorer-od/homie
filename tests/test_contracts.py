"""Contract schema, example, and round-trip tests (CON-2, CON-3, SCH-2, EXA-1)."""

import json
import re
from pathlib import Path
from typing import Any, cast

import pytest
from pydantic import ValidationError

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_grant_1 import Grant
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_patch_settings_1 import PatchSettings
from contracts.generated.homie_picture_1 import Picture
from contracts.generated.homie_preferences_1 import Preferences
from contracts.generated.homie_request_1 import Request
from contracts.generated.homie_sound_1 import Sound
from contracts.generated.homie_talk_1 import Talk

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "contracts" / "schemas"
EXAMPLES = ROOT / "contracts" / "examples"

MODELS: dict[str, Any] = {
    "homie.pair.1": Pair,
    "homie.hello.1": Hello,
    "homie.request.1": Request,
    "homie.answer.1": Answer,
    "homie.item.1": Item,
    "homie.approval.1": Approval,
    "homie.grant.1": Grant,
    "homie.preferences.1": Preferences,
    "homie.talk.1": Talk,
    "homie.sound.1": Sound,
    "homie.picture.1": Picture,
    "homie.patch_settings.1": PatchSettings,
}

INBOUND = (
    "homie.pair.1",
    "homie.hello.1",
    "homie.request.1",
    "homie.preferences.1",
    "homie.talk.1",
)
FORBIDDEN_SEGMENTS = {
    "home",
    "household",
    "actor",
    "person",
    "user",
    "grant",
    "grants",
    "permission",
    "permissions",
    "role",
}
MIN_INVALID = 3

# Exact (field_name, expected_error_type_prefix) for every invalid-<reason>.json sample.
EXPECTED_ERRORS: dict[str, tuple[str, str]] = {
    "invalid-negative-revision": ("revision", "greater_than_equal"),
    "invalid-overlong-session": ("session_seconds", "less_than_equal"),
    "invalid-missing-reference": ("reference", "missing"),
    "invalid-bad-decision": ("decision", "literal_error"),
    "invalid-missing-details": ("details", "missing"),
    "invalid-negative-expiry": ("expires_at", "greater_than_equal"),
    "invalid-missing-code": ("code", "missing"),
    "invalid-wrong-format": ("format", "literal_error"),
    "invalid-empty-parts": ("parts", "too_short"),
    "invalid-missing-working-parts": ("working_parts", "missing"),
    "invalid-bad-language": ("language", "string_pattern_mismatch"),
    "invalid-bad-working-parts": ("working_parts", "string_pattern_mismatch"),
    "invalid-held-false": ("held", "literal_error"),
    "invalid-empty-text": ("text", "string_too_short"),
    "invalid-missing-request-id": ("request_id", "missing"),
    "invalid-bad-status": ("status", "literal_error"),
    "invalid-bad-signal": ("signal", "literal_error"),
    "invalid-missing-id": ("id", "missing"),
    "invalid-bad-kind": ("kind", "literal_error"),
    "invalid-bad-version": ("version", "string_too_short"),
    "invalid-missing-item-digest": ("item_digest", "missing"),
    "invalid-negative-ends-at": ("ends_at", "greater_than_equal"),
    "invalid-wrong-grant-format": ("format", "literal_error"),
    "invalid-missing-receiver": ("receiver", "missing"),
    "invalid-missing-ends-at": ("ends_at", "missing"),
    "invalid-missing-stopped": ("stopped", "missing"),
    "invalid-bad-lasts": ("lasts", "literal_error"),
    "invalid-negative-until": ("until", "greater_than_equal"),
    "invalid-bad-offer": ("offers", "literal_error"),
    "invalid-bad-step": ("step", "literal_error"),
    "invalid-bad-picture-kind": ("kind", "literal_error"),
    "invalid-no-width": ("width", "greater_than_equal"),
    "invalid-missing-byte-count": ("byte_count", "missing"),
    "invalid-huge-picture": ("byte_count", "less_than_equal"),
    "invalid-zero-revision": ("revision", "greater_than_equal"),
    "invalid-loud-volume": ("volume", "less_than_equal"),
    "invalid-missing-voice": ("voice", "missing"),
    "invalid-bad-idle": ("idle", "literal_error"),
    "invalid-late-quiet-hour": ("quiet_from", "less_than_equal"),
    "invalid-bad-part-result": ("result", "literal_error"),
    "invalid-wide-screen": ("screen_width", "less_than_equal"),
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
            assert model.model_validate(data) is not None
        for path in invalids:
            assert path.stem in EXPECTED_ERRORS, f"unmapped invalid sample: {path.name}"
            expected_field, expected_type = EXPECTED_ERRORS[path.stem]
            data = json.loads(path.read_text())
            with pytest.raises(ValidationError) as exc_info:
                model.model_validate(data)
            errors = exc_info.value.errors()
            exact = any(
                expected_field in {str(part) for part in err["loc"]}
                and err["type"] == expected_type
                for err in errors
            )
            assert exact, f"{path.name}: expected ({expected_field}, {expected_type}), got {errors}"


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
        props = _property_names(schema)
        assert "patch_id" not in props, f"{fmt} must not declare patch_id (key decides identity)"
        for name in props:
            segments = set(re.split(r"[^a-z0-9]+", name.lower()))
            assert not (segments & FORBIDDEN_SEGMENTS), f"{fmt} field {name!r} violates SCH-2"


def test_con1_extensible_languages_parts_and_actions() -> None:
    req = Request.model_validate(
        {
            "format": "homie.request/1",
            "request_id": "r-ta",
            "text": "வணக்கம்",
            "held": True,
            "language": "ta",
        }
    )
    assert req.language == "ta"
    hello = Hello.model_validate(
        {"format": "homie.hello/1", "working_parts": ["mic", "scale"], "language": "ta"}
    )
    assert "scale" in hello.working_parts
    item_schema = json.loads((SCHEMAS / "homie.item.1.schema.json").read_text())
    assert "forbidden_domains" not in item_schema["properties"]


def test_con1_a_hello_from_an_older_patch_still_passes() -> None:
    old = {"format": "homie.hello/1", "working_parts": ["mic"]}
    hello = Hello.model_validate(old)
    assert hello.model_dump(exclude_unset=True) == old
    assert (hello.screen_width, hello.screen_height, hello.program) == (0, 0, "")
    assert hello.part_results == []


def test_con1_settings_leave_out_only_the_time() -> None:
    """A forgotten setting is refused, so a default never changes what an admin chose."""
    full = json.loads((EXAMPLES / "homie.patch_settings.1" / "valid-with-time.json").read_text())
    optional = {name for name in full if not PatchSettings.model_fields[name].is_required()}
    assert optional == {"now", "utc_offset"}
    assert set(full) == set(PatchSettings.model_fields)


# What a patch sends or reads, so its C code needs the names and limits.
SPOKEN_BY_PATCHES = ("pair", "hello", "talk", "answer", "sound", "picture", "patch_settings")


@pytest.mark.parametrize("name", SPOKEN_BY_PATCHES)
def test_con1_a_message_of_a_patch_has_a_c_header(name: str) -> None:
    """What is inside is compared by GEN-1. This one notices a header that is gone."""
    header = ROOT / "contracts" / "generated" / f"homie_{name}_1.h"
    assert f"#define HOMIE_{name.upper()}_1_FORMAT_IS " in header.read_text()


FACTS = ("about", "effect", "leaves", "undo")


def test_con1_ability_facts_are_optional_and_read_as_unstated() -> None:
    item = Item.model_validate_json((EXAMPLES / "homie.item.1" / "valid-skill.json").read_text())
    ability = item.abilities[0].model_dump()
    assert {name: ability.get(name) for name in FACTS} == dict.fromkeys(FACTS, "unstated")
    assert ability.get("description") == ""


def test_con1_an_answer_is_not_waiting_unless_it_says_so() -> None:
    answer = Answer(format="homie.answer/1", request_id="r-1", status="done")
    assert answer.model_dump().get("waiting") is False


def test_con2_an_approval_has_a_format_of_its_own() -> None:
    assert (SCHEMAS / "homie.approval.1.schema.json").is_file()
    assert len(list((EXAMPLES / "homie.approval.1").glob("invalid-*.json"))) >= MIN_INVALID


def test_con1_approval_duration_and_claim_are_optional_with_safe_defaults() -> None:
    sample = (EXAMPLES / "homie.approval.1" / "valid-pending.json").read_text()
    approval = Approval.model_validate_json(sample).model_dump()
    assert approval.get("offers") == ["once"]
    assert approval.get("lasts") == "once"
    assert approval.get("until") == 0
    assert approval.get("claim") is False


def test_con2_a_grant_has_a_format_of_its_own() -> None:
    schema_path = SCHEMAS / "homie.grant.1.schema.json"
    assert schema_path.is_file()
    assert len(list((EXAMPLES / "homie.grant.1").glob("invalid-*.json"))) >= MIN_INVALID
    props = json.loads(schema_path.read_text())["properties"]
    assert {"item_digest", "target_digest", "stopped", "ends_at"} <= set(props)


OPTIONAL_GRANT_FIELDS = frozenset({"patch_name"})


def test_con2_a_grant_leaves_nothing_unsaid() -> None:
    """Every required grant field has no default; only optional display patch_name has a default."""
    schema = json.loads((SCHEMAS / "homie.grant.1.schema.json").read_text())
    assert set(schema["required"]) == set(schema["properties"]) - OPTIONAL_GRANT_FIELDS
    defaulted = {name for name, field in schema["properties"].items() if "default" in field}
    assert defaulted == OPTIONAL_GRANT_FIELDS


@pytest.mark.parametrize("left_out", sorted(set(Grant.model_fields) - OPTIONAL_GRANT_FIELDS))
def test_con2_a_grant_without_one_of_its_fields_is_refused(left_out: str) -> None:
    """The code made from the format refuses it too, and says which field is missing."""
    grant = json.loads((EXAMPLES / "homie.grant.1" / "valid-always.json").read_text())
    del grant[left_out]
    with pytest.raises(ValidationError) as refused:
        Grant.model_validate(grant)
    assert [(e["type"], e["loc"]) for e in refused.value.errors()] == [("missing", (left_out,))]


def test_con2_the_examples_follow_one_another_pair_hello_request_answer() -> None:
    """The basic examples form one exchange: the answer answers the example request."""

    def example(fmt: str, name: str) -> Any:
        return MODELS[fmt].model_validate(json.loads((EXAMPLES / fmt / name).read_text()))

    pair = example("homie.pair.1", "valid-basic.json")
    hello = example("homie.hello.1", "valid-basic.json")
    request = example("homie.request.1", "valid-english.json")
    answer = example("homie.answer.1", "valid-done.json")
    assert pair.parts
    assert hello.working_parts
    assert request.held is True
    assert answer.request_id == request.request_id

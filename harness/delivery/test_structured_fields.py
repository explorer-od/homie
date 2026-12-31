"""Structured tool input discovery, clarification, and targeted correction tests (016 R4/R5)."""

import pytest

from harness.delivery.structured_fields import (
    FieldValidationError,
    StructuredDraft,
    StructuredDraftStore,
    ToolInputSchema,
    apply_field_value,
    argument_digest,
    correct_field,
    missing_fields,
    next_question,
)
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService

# Skill-owned shopping schema (lives in skill/fixture, not in harness/delivery).
SHOPPING_SCHEMA = {
    "type": "object",
    "properties": {
        "product": {"type": "string", "description": "Which product?"},
        "pack_size": {
            "type": "string",
            "description": "Which pack size?",
            "pattern": r"^[0-9]+ ?(ml|l|g|kg)$",
        },
        "quantity": {
            "type": "integer",
            "description": "How many packs?",
            "minimum": 1,
            "maximum": 20,
        },
        "delivery_date": {"type": "string", "description": "Delivery date"},
        "express": {"type": "boolean", "description": "Express delivery?"},
        "tags": {"type": "array", "description": "Tags"},
        "meta": {"type": "object", "description": "Metadata"},
    },
    "required": ["product", "pack_size", "quantity"],
}

# Unrelated second skill: podcast player.
PODCAST_SCHEMA = {
    "type": "object",
    "properties": {
        "show": {"type": "string", "description": "Which podcast?"},
        "episode": {"type": "integer", "description": "Which episode number?", "minimum": 1},
        "speed": {
            "type": "number",
            "description": "Playback speed?",
            "minimum": 0.5,
            "maximum": 3.0,
        },
        "output": {"type": "string", "description": "Which speaker?", "enum": ["bath", "kitchen"]},
    },
    "required": ["show", "episode", "output"],
}


def test_del_016_discovers_missing_fields_and_corrects_second_number_preserving_types() -> None:
    """016 R4/R5: Discovers missing fields, corrects one field, preserves types, updates digest."""
    schema = ToolInputSchema.from_json_schema("shop.cart.add", SHOPPING_SCHEMA)
    args: dict[str, object] = {
        "product": "Mild Shampoo",
        "delivery_date": "2027-01-05",
        "express": True,
        "tags": ["bathroom", "refill"],
        "meta": {"aisle": 4},
    }
    assert [f.name for f in missing_fields(schema, args)] == ["pack_size", "quantity"]
    q1 = next_question(schema, args)
    assert q1 == ("pack_size", "Which pack size?", ())

    args = apply_field_value(schema, args, "pack_size", "500ml")
    assert next_question(schema, args) == ("quantity", "How many packs?", ())
    args = apply_field_value(schema, args, "quantity", "1")
    assert next_question(schema, args) is None

    # Correct ONLY quantity 1 -> 2: preserves pack_size, date, bool, list, dict & updates digest.
    before_digest = argument_digest("shop.cart.add", args)
    updated, invalidated = correct_field(schema, args, "quantity", 2.0)
    assert invalidated is True
    assert argument_digest("shop.cart.add", updated) != before_digest
    expected_qty = 2
    assert updated["quantity"] == expected_qty
    assert type(updated["quantity"]) is int
    assert updated["pack_size"] == "500ml"
    assert updated["delivery_date"] == "2027-01-05"
    assert updated["express"] is True
    assert updated["tags"] == ["bathroom", "refill"]
    assert updated["meta"] == {"aisle": 4}

    # Same-value correction does not invalidate consent.
    _, same_invalidated = correct_field(schema, updated, "quantity", 2)
    assert same_invalidated is False


def test_del_016_unrelated_podcast_skill_and_restart_persistence() -> None:
    """016 R5: Same generic engine serves an unrelated podcast skill and survives restart."""
    schema = ToolInputSchema.from_json_schema("podcast.play", PODCAST_SCHEMA)
    args: dict[str, object] = {"show": "Science Weekly"}
    assert next_question(schema, args) == ("episode", "Which episode number?", ())

    store = FakeStore()
    drafts1 = StructuredDraftStore(RecordsService(store, FakeClock(1000.0)))
    drafts1.save("home-a", StructuredDraft("job-1", "podcast.play", args, "episode"))

    # Simulate restart with fresh store wrapper.
    drafts2 = StructuredDraftStore(RecordsService(store, FakeClock(1005.0)))
    loaded = drafts2.load("home-a", "job-1")
    assert loaded is not None
    assert loaded.pending_field == "episode"
    assert drafts2.load("home-b", "job-1") is None

    args = apply_field_value(schema, loaded.arguments, loaded.pending_field, "12")
    args = apply_field_value(schema, args, "output", "bath")
    args = apply_field_value(schema, args, "speed", "1.5")
    assert next_question(schema, args) is None
    expected_ep = 12
    expected_speed = 1.5
    assert args["episode"] == expected_ep
    assert args["speed"] == expected_speed
    assert args["output"] == "bath"

    drafts2.clear("home-a", "job-1")


def test_del_016_clear_returns_none_and_keeps_other_home_isolated() -> None:
    """CON-17: Interleaved two-home drafts stay isolated and clear() makes load() return None."""
    store = FakeStore()
    drafts = StructuredDraftStore(RecordsService(store, FakeClock(1000.0)))
    drafts.save("home-a", StructuredDraft("job-1", "podcast.play", {"show": "Sci"}, "episode"))
    drafts.save("home-b", StructuredDraft("job-1", "podcast.play", {"show": "News"}, "episode"))
    drafts.clear("home-a", "job-1")
    assert drafts.load("home-a", "job-1") is None
    still_b = drafts.load("home-b", "job-1")
    assert still_b is not None
    assert still_b.arguments["show"] == "News"


def test_del_016_validation_rejects_bad_schemas_and_invalid_typed_values() -> None:
    """Rejects malformed schemas, unknown fields, bool-for-int, out-of-bounds, and bad patterns."""
    with pytest.raises(FieldValidationError):
        ToolInputSchema.from_json_schema("bad", {})
    with pytest.raises(FieldValidationError):
        ToolInputSchema.from_json_schema("bad", {"properties": {"x": "not-a-dict"}})
    with pytest.raises(FieldValidationError):
        ToolInputSchema.from_json_schema("bad", {"properties": {"x": {"type": "null"}}})

    shop = ToolInputSchema.from_json_schema("shop", SHOPPING_SCHEMA)
    pod = ToolInputSchema.from_json_schema("pod", PODCAST_SCHEMA)
    with pytest.raises(FieldValidationError):
        apply_field_value(shop, {}, "ghost", "x")
    for field, bad in (
        ("product", ""),
        ("product", 123),
        ("pack_size", "large"),
        ("quantity", True),
        ("quantity", 1.5),
        ("quantity", "two"),
        ("quantity", 0),
        ("quantity", 21),
        ("express", "maybe"),
        ("express", 1),
        ("tags", "not-a-list"),
        ("meta", "not-a-dict"),
    ):
        with pytest.raises(FieldValidationError):
            apply_field_value(shop, {}, field, bad)

    bad_nums: tuple[object, ...] = (True, "fast", float("inf"), 0.1, 4.0, [])
    for bad_num in bad_nums:
        with pytest.raises(FieldValidationError):
            apply_field_value(pod, {}, "speed", bad_num)
    with pytest.raises(FieldValidationError):
        apply_field_value(pod, {}, "output", "garage")

    # Boolean string parsing works for both true and false, and list/dict copy cleanly.
    parsed = apply_field_value(shop, {}, "express", "yes")
    assert parsed["express"] is True
    parsed = apply_field_value(shop, parsed, "express", "no")
    assert parsed["express"] is False
    bool_off = False
    parsed = apply_field_value(shop, parsed, "express", bool_off)
    assert parsed["express"] is False
    parsed = apply_field_value(shop, parsed, "tags", ["a"])
    parsed = apply_field_value(shop, parsed, "meta", {"k": 1})
    assert parsed["tags"] == ["a"]
    assert parsed["meta"] == {"k": 1}
    expected_speed = 2.0
    assert apply_field_value(pod, {}, "speed", expected_speed)["speed"] == expected_speed


def test_del_016_numeric_enums_and_invalid_regex_pattern() -> None:
    """Rejects out-of-enum integer/number values and invalid schema regex patterns."""
    enum_schema = ToolInputSchema.from_json_schema(
        "enum.test",
        {
            "type": "object",
            "properties": {
                "tier": {"type": "integer", "enum": [1, 2]},
                "ratio": {"type": "number", "enum": [0.5, 1.5]},
                "broken": {"type": "string", "pattern": "[unclosed"},
            },
            "required": ["tier", "ratio"],
        },
    )
    expected_tier = 2
    expected_ratio = 1.5
    assert apply_field_value(enum_schema, {}, "tier", expected_tier)["tier"] == expected_tier
    assert apply_field_value(enum_schema, {}, "ratio", expected_ratio)["ratio"] == expected_ratio
    with pytest.raises(FieldValidationError):
        apply_field_value(enum_schema, {}, "tier", 99)
    with pytest.raises(FieldValidationError):
        apply_field_value(enum_schema, {}, "ratio", 9.9)
    with pytest.raises(FieldValidationError):
        apply_field_value(enum_schema, {}, "broken", "abc")

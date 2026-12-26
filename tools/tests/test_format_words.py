"""The made code and every format refusal, word for word (TOL-1, TOL-3)."""

import json
from pathlib import Path
from typing import Any

import pytest

from tools.checks import formats
from tools.checks.result import Context, Finding, Result
from tools.checks.runner import ToolMissingError
from tools.tests.helpers import new_repo, write

NAME = "contracts/schemas/homie.note.1.schema.json"
MADE = "contracts/generated/homie_note_1.py"
WORD: dict[str, Any] = {"type": "string", "description": "W", "maxLength": 5}
COUNT: dict[str, Any] = {"type": "integer", "description": "N", "minimum": 1, "maximum": 2}


def without(field: dict[str, Any], *names: str) -> dict[str, Any]:
    return {k: v for k, v in field.items() if k not in names}


def note(**fields: dict[str, Any]) -> dict[str, Any]:
    return {
        "$schema": "https://example.invalid/schema",
        "$id": "note",
        "title": "Note",
        "description": "A note",
        "type": "object",
        "properties": fields or {"words": WORD},
        "required": [n for n, f in (fields or {"words": WORD}).items() if "default" not in f],
    }


EVERYTHING = note(
    kind=WORD | {"const": "a"},
    pick=WORD | {"enum": ["a", "b"], "default": "a"},
    level={"type": "integer", "description": "L", "enum": [1, 2]},
    words=WORD | {"minLength": 1, "pattern": "^a"},
    ratio={"type": "number", "description": "R", "minimum": 0.5, "maximum": 1.5},
    on={"type": "boolean", "description": "O", "default": False},
    many_parts={
        "type": "array",
        "description": "M",
        "minItems": 1,
        "maxItems": 3,
        "items": {
            "type": "object",
            "description": "P",
            "properties": {"n": COUNT},
            "required": ["n"],
        },
    },
    counts={"type": "array", "description": "C", "maxItems": 2, "items": COUNT},
    picks={"type": "array", "description": "K", "maxItems": 2, "items": WORD | {"enum": ["a"]}},
)
EVERYTHING_MADE = '''"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class NoteManyPartsItem(BaseModel):
    "P"

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    n: int = Field(description="N", le=2, ge=1)


class Note(BaseModel):
    "A note"

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    kind: Literal["a"] = Field(description="W")
    pick: Literal["a", "b"] = Field(default="a", description="W")
    level: Literal[1, 2] = Field(description="L")
    words: str = Field(description="W", max_length=5, min_length=1, pattern="^a")
    ratio: float = Field(description="R", le=1.5, ge=0.5)
    on: bool = Field(default=False, description="O")
    many_parts: list[NoteManyPartsItem] = Field(description="M", max_length=3, min_length=1)
    counts: list[Annotated[int, Field(le=2, ge=1)]] = Field(description="C", max_length=2)
    picks: list[Literal["a"]] = Field(description="K", max_length=2)
'''
PLAIN_MADE = '''"""Made from a format file by tools/checks/formats.py. Do not edit."""

from pydantic import BaseModel, ConfigDict, Field


class Note(BaseModel):
    "A note"

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    words: str = Field(description="W", max_length=5)
'''


SETTINGS = {"pyproject.toml": "[tool.ruff]\nline-length = 100\n"}


@pytest.mark.parametrize(("content", "made"), [(EVERYTHING, EVERYTHING_MADE), (note(), PLAIN_MADE)])
def test_tol1_the_made_code_is_exactly_this(
    tmp_path: Path, content: dict[str, Any], made: str
) -> None:
    write(tmp_path, SETTINGS)

    assert formats.make(tmp_path, content) == made


LIST: dict[str, Any] = {"type": "array", "description": "L", "maxItems": 2, "items": WORD}
PART: dict[str, Any] = {
    "type": "object",
    "description": "P",
    "properties": {"a": WORD},
    "required": ["a"],
}


REFUSALS: list[tuple[dict[str, Any], str]] = [
    (note(words=WORD | {"type": "null"}), "NoteWords: unknown type 'null'"),
    (note(words=WORD | {"type": ["string"]}), "NoteWords: unknown type ['string']"),
    (
        note(words=WORD | {"z": 1, "format": "x"}),
        "NoteWords: ['format', 'z'] is not supported",
    ),
    (
        note(words=without(WORD, "description")),
        "NoteWords: needs a description of 1 to 70 characters",
    ),
    (
        note(words=WORD | {"description": ""}),
        "NoteWords: needs a description of 1 to 70 characters",
    ),
    (
        note(words=WORD | {"description": "x" * 71}),
        "NoteWords: needs a description of 1 to 70 characters",
    ),
    (note(words=without(WORD, "maxLength")), "NoteWords: needs ['maxLength']"),
    (
        note(n=without(COUNT, "minimum", "maximum")),
        "NoteN: needs ['maximum', 'minimum']",
    ),
    (note(parts=without(LIST, "items")), "NoteParts: needs ['items']"),
    (note(parts=LIST | {"items": {}}), "NoteParts: needs ['items']"),
    (note(parts=without(LIST, "maxItems")), "NoteParts: needs ['maxItems']"),
    (
        note(words=WORD | {"enum": ["a"], "const": "a"}),
        "NoteWords: give enum or const, not both",
    ),
    (note(words=WORD | {"enum": []}), "NoteWords: the fixed values must be string values"),
    (
        note(words=WORD | {"enum": ["a", 1]}),
        "NoteWords: the fixed values must be string values",
    ),
    (note(n=COUNT | {"const": True}), "NoteN: the fixed values must be integer values"),
    (note(words=WORD | {"maxLength": "5"}), "NoteWords: maxLength has the wrong kind of value"),
    (note(words=WORD | {"pattern": 5}), "NoteWords: pattern has the wrong kind of value"),
    (note(n=COUNT | {"minimum": True}), "NoteN: minimum has the wrong kind of value"),
    (note(**{"a b": WORD}), "Note: 'a b' can't be used as a name"),
    (note(int=WORD), "Note: 'int' can't be used as a name"),
    (note() | {"title": "class"}, "title: 'class' can't be used as a name"),
    (without(note(), "title"), "title: '' can't be used as a name"),
    (
        note(parts=LIST | {"items": WORD | {"default": "a"}}),
        "NoteParts: a list item can't have a default",
    ),
    (
        note() | {"required": []},
        "words: an optional field needs a default, a required one none",
    ),
    (
        note(words=WORD | {"default": "a"}) | {"required": ["words"]},
        "words: an optional field needs a default, a required one none",
    ),
    (note() | {"title": "Field"}, "Field: two types would get this name"),
    (
        note(parts=LIST | {"items": PART}, parts_item=PART),
        "NotePartsItem: two types would get this name",
    ),
    (note() | {"required": ["words", "x"]}, "Note: requires a field it doesn't describe"),
    (WORD, "format: the whole message must be an object"),
    (note() | {"type": "none"}, "format: unknown type 'none'"),
]


@pytest.mark.parametrize(("content", "message"), REFUSALS)
def test_tol3_each_format_refusal(tmp_path: Path, content: dict[str, Any], message: str) -> None:
    with pytest.raises(formats.SchemaError) as refused:
        formats.make(tmp_path, content)

    assert str(refused.value) == message


@pytest.mark.parametrize("length", [1, 70])
def test_tol1_the_shortest_and_longest_description_pass(tmp_path: Path, length: int) -> None:
    assert formats.make(tmp_path, note(words=WORD | {"description": "x" * length}))


def test_tol3_made_code_that_cannot_work_says_why(tmp_path: Path) -> None:
    with pytest.raises(formats.SchemaError) as refused:
        formats.make(tmp_path, note(words=WORD | {"default": "too long"}))

    start = "the made code does not work: "
    text = str(refused.value)
    assert text.startswith(start + "1 validation error")
    assert "string_too_long" in text or "at most 5" in text
    assert len(text) <= len(start) + 200


def test_tol2_a_formatter_that_fails_is_named(tmp_path: Path) -> None:
    write(tmp_path, {"pyproject.toml": "[tool.ruff]\nline-length = 'wide'\n"})

    with pytest.raises(ToolMissingError) as refused:
        formats.make(tmp_path, note())

    text = str(refused.value)
    assert text.startswith("ruff format: ruff failed")
    assert len(text) <= len("ruff format: ") + 200


UNCHECKED = "keep one file for each format, at contracts/schemas/<name>.schema.json"
REMAKE = "run `uv run python -m tools.checks.formats`"


def test_tol3_each_file_refusal(tmp_path: Path) -> None:
    good = json.dumps(note())
    write(
        tmp_path,
        {
            NAME: good,
            "contracts/generated/__init__.py": "",
            "contracts/generated/old_1.py": "",
            "contracts/generated/test_ok.py": "x = 1\n",
            "contracts/generated/notes.md": "x\n",
            "contracts/schemas/homie.bad.1.schema.json": "[]",
            "contracts/schemas/homie.note_1.schema.json": good,
            "contracts/schemas/loose.json": good,
            "contracts/schemas/readme.md": "x\n",
            "other/x.schema.json": good,
            "other/x.json": good,
        },
    )

    assert formats.check(Context(tmp_path, "unused")) == Result(
        "formats",
        (
            Finding(
                "SCH-1",
                "contracts/schemas/homie.note_1.schema.json",
                "would not be checked",
                UNCHECKED,
            ),
            Finding("SCH-1", "contracts/schemas/loose.json", "would not be checked", UNCHECKED),
            Finding("SCH-1", "other/x.schema.json", "would not be checked", UNCHECKED),
            Finding(
                "SCH-1",
                "contracts/schemas/homie.bad.1.schema.json",
                "a format file holds one object",
                "repair the format file",
            ),
            Finding("GEN-1", MADE, "is not what the format file makes", REMAKE),
            Finding("GEN-1", "contracts/generated/old_1.py", "has no format file", "delete it"),
        ),
        "3 format files",
    )


def test_tol3_unreadable_json_says_where(tmp_path: Path) -> None:
    write(tmp_path, {NAME: "{"})

    [finding] = formats.check(Context(tmp_path)).findings

    assert finding.problem.startswith("not readable JSON: Expecting property name")
    assert (finding.rule, finding.where, finding.fix) == ("SCH-1", NAME, "repair the format file")


def compared(root: Path, old: dict[str, Any], new: dict[str, Any] | None) -> Result:
    write(root, {NAME: json.dumps(old), "contracts/schemas/readme.md": "x"})
    formats.write_all(root)
    base = new_repo(root, {})
    if new is None:
        (root / NAME).unlink()
        (root / MADE).unlink()
    else:
        write(root, {NAME: json.dumps(new)})
        formats.write_all(root)
    return formats.check(Context(root, base))


BROKEN = Finding(
    "CON-1",
    NAME,
    "old messages would stop working",
    "only add optional fields, or add a new major version beside this one",
)
OPTIONAL = WORD | {"default": "a"}


@pytest.mark.parametrize(
    ("old", "new", "breaks"),
    [
        (note(), note(), False),
        (note(), note(words=WORD | {"description": "Other"}) | {"title": "Memo"}, False),
        (note(), note(words=WORD, more=OPTIONAL), False),
        (note(a=PART), note(a=PART | {"properties": {"a": WORD, "b": OPTIONAL}}), False),
        (
            note(a=LIST | {"items": PART}),
            note(a=LIST | {"items": PART | {"properties": {"a": WORD, "b": OPTIONAL}}}),
            False,
        ),
        (note(a=LIST | {"items": PART}), note(a=LIST), True),
        (note(a=LIST), note(a=LIST | {"maxItems": 1}), True),
        (note(a=LIST), note(a=WORD), True),
        (note(a=WORD), note(a=LIST), True),
        (note(a=PART), note(a=WORD), True),
        (note(title=WORD), note(title=WORD | {"maxLength": 4}), True),
        (note(words=WORD, more=OPTIONAL), note(words=WORD), True),
        (note(), None, True),
    ],
)
def test_tol1_only_added_optional_fields_are_compatible(
    tmp_path: Path, old: dict[str, Any], new: dict[str, Any] | None, *, breaks: bool
) -> None:
    result = compared(tmp_path, old, new)

    count = 0 if new is None else 1
    assert result == Result("formats", (BROKEN,) if breaks else (), f"{count} format files")


def test_tol3_nothing_to_compare_is_said(tmp_path: Path) -> None:
    write(tmp_path, {"a.md": ""})
    assert formats.check(Context(tmp_path)) == Result("formats", not_applicable="no schemas yet")

    write(tmp_path, {NAME: json.dumps(note())})
    formats.write_all(tmp_path)
    assert formats.check(Context(tmp_path)) == Result(
        "formats", (), "1 format files, not compared with an earlier version"
    )

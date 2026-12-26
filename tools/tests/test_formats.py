"""Message formats and the types made from them."""

import copy
import json
import runpy
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from tools.checks import formats
from tools.checks.result import Context
from tools.checks.runner import ToolMissingError
from tools.tests.helpers import commit, new_repo, write

NAME = "contracts/schemas/homie.note.1.schema.json"
MADE = "contracts/generated/homie_note_1.py"


def text_field(**more: Any) -> dict[str, Any]:
    return {"type": "string", "description": "Some words", "maxLength": 5} | more


def schema(**fields: dict[str, Any]) -> dict[str, Any]:
    fields = fields or {"words": text_field()}
    return {
        "title": "Note",
        "description": "A note",
        "type": "object",
        "properties": fields,
        "required": [n for n, f in fields.items() if "default" not in f],
    }


def project(tmp_path: Path, content: dict[str, Any]) -> Context:
    return Context(write(tmp_path, {NAME: json.dumps(content)}))


def found(context: Context) -> str:
    return "\n".join(map(str, formats.check(context).findings))


def test_tol1_a_format_file_becomes_a_checked_type(tmp_path: Path) -> None:
    count = {"type": "integer", "description": "How many", "minimum": 0, "maximum": 9}
    part = {
        "type": "object",
        "description": "One part",
        "properties": {"kind": text_field(enum=["a", "b"])},
        "required": ["kind"],
    }
    parts = {"type": "array", "description": "Parts", "maxItems": 2, "items": part}
    version = text_field(const="1", default="1")
    made = formats.make(tmp_path, schema(count=count, parts=parts, version=version))
    space: dict[str, Any] = {}
    exec(made, space)
    note = space["Note"]

    good = {"count": 1, "parts": [{"kind": "a"}], "extra": "kept"}
    assert note.model_validate(good).model_dump(exclude_unset=True) == good
    for bad in [{"count": "1"}, {"count": 10}, {"parts": [{"kind": "c"}]}, {"version": "2"}]:
        with pytest.raises(ValidationError):
            note.model_validate(good | bad)
    with pytest.raises(ValidationError):
        note.model_validate({"parts": []})


@pytest.mark.parametrize(
    "field",
    [
        {"type": "string", "maxLength": 5},
        {"type": "string", "description": "No limit"},
        {"type": "integer", "description": "No range", "minimum": 0},
        {"type": "array", "description": "No limit", "items": text_field()},
        {"type": "null", "description": "Unknown type"},
        text_field(format="email"),
        text_field(description="x" * 71),
        {"type": "object", "description": "Empty", "properties": {}, "title": "no good"},
    ],
)
def test_tol1_a_field_that_cannot_be_checked_is_refused(
    tmp_path: Path, field: dict[str, Any]
) -> None:
    with pytest.raises(formats.SchemaError):
        formats.make(tmp_path, schema(words=field))


@pytest.mark.parametrize("name", ["bad name", "_hidden", "class", "model_config"])
def test_tol1_a_name_that_would_break_the_code_is_refused(tmp_path: Path, name: str) -> None:
    with pytest.raises(formats.SchemaError):
        formats.make(tmp_path, schema(**{name: text_field()}))


def test_tol1_an_optional_field_needs_a_default(tmp_path: Path) -> None:
    content = schema()
    content["required"] = []

    with pytest.raises(formats.SchemaError):
        formats.make(tmp_path, content)


def test_tol1_made_files_must_match_their_format_files(tmp_path: Path) -> None:
    context = project(tmp_path, schema())
    assert "is not what the format file makes" in found(context)

    formats.write_all(tmp_path)
    assert found(context) == ""

    write(tmp_path, {MADE: (tmp_path / MADE).read_text() + "\n# by hand\n"})
    assert "is not what the format file makes" in found(context)

    formats.write_all(tmp_path)
    write(tmp_path, {"contracts/generated/old_1.py": "x = 1\n"})
    assert "has no format file" in found(context)


@pytest.mark.parametrize("content", ["not json", "[]", "{}"])
def test_tol2_an_unreadable_format_file_is_refused(tmp_path: Path, content: str) -> None:
    write(tmp_path, {NAME: content})

    assert NAME in found(Context(tmp_path))


def test_tol2_no_format_files_is_not_applicable(tmp_path: Path) -> None:
    assert formats.check(Context(tmp_path)).not_applicable


def after(tmp_path: Path, new: dict[str, Any] | None) -> str:
    """What the check says when the format on main changes to `new`."""
    base = new_repo(tmp_path, {NAME: json.dumps(schema())})
    if new is None:
        (tmp_path / NAME).unlink()
        write(tmp_path, {"contracts/schemas/homie.other.1.schema.json": json.dumps(schema())})
    else:
        write(tmp_path, {NAME: json.dumps(new)})
    formats.write_all(tmp_path)
    commit(tmp_path, "docs: change", {})
    return found(Context(tmp_path, base))


def test_tol1_a_new_optional_field_keeps_old_messages_working(tmp_path: Path) -> None:
    more = schema(words=text_field(), extra=text_field(default=""))
    more["properties"]["words"]["description"] = "Clearer words"

    assert after(tmp_path, more) == ""


def changed(**top: Any) -> dict[str, Any]:
    return copy.deepcopy(schema()) | top


@pytest.mark.parametrize(
    "new",
    [
        schema(other=text_field()),
        schema(words=text_field(maxLength=4)),
        schema(words=text_field(), extra=text_field()),
        changed(required=[], properties={"words": text_field(default="")}),
        None,
    ],
)
def test_tol1_a_change_that_breaks_old_messages_is_refused(
    tmp_path: Path, new: dict[str, Any] | None
) -> None:
    assert "CON-1" in after(tmp_path, new)


def test_tol1_running_the_tool_writes_the_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project(tmp_path, schema())
    monkeypatch.chdir(tmp_path)

    runpy.run_path(str(Path(formats.__file__)), run_name="__main__")

    assert (tmp_path / MADE).is_file()


@pytest.mark.parametrize("name", ["schema", "copy"])
def test_tol1_a_name_the_type_already_uses_is_refused(tmp_path: Path, name: str) -> None:
    with pytest.raises(formats.SchemaError):
        formats.make(tmp_path, schema(**{name: text_field()}))


def test_tol1_two_types_with_one_name_are_refused(tmp_path: Path) -> None:
    with pytest.raises(formats.SchemaError):
        formats.make(tmp_path, schema() | {"title": "Field"})


def test_tol1_a_list_that_changes_what_it_holds_is_refused(tmp_path: Path) -> None:
    def listing(limit: int) -> dict[str, Any]:
        items = text_field(maxLength=limit)
        return schema(parts={"type": "array", "description": "P", "maxItems": 2, "items": items})

    write(tmp_path, {"contracts/schemas/homie.list.1.schema.json": json.dumps(listing(5))})
    formats.write_all(tmp_path)
    base = new_repo(tmp_path, {})
    write(tmp_path, {"contracts/schemas/homie.list.1.schema.json": json.dumps(listing(4))})
    formats.write_all(tmp_path)

    assert "CON-1" in found(Context(tmp_path, base))


def test_tol2_a_formatter_that_cannot_run_is_reported(tmp_path: Path) -> None:
    write(tmp_path, {"pyproject.toml": "[tool.ruff]\nline-length = 'wide'\n"})

    with pytest.raises(ToolMissingError):
        formats.make(tmp_path, schema())


def test_tol1_a_message_must_be_an_object(tmp_path: Path) -> None:
    with pytest.raises(formats.SchemaError):
        formats.make(tmp_path, text_field())


def listing(items: dict[str, Any]) -> dict[str, Any]:
    return schema(parts={"type": "array", "description": "P", "maxItems": 2, "items": items})


def loaded(tmp_path: Path, content: dict[str, Any]) -> Any:
    space: dict[str, Any] = {}
    exec(formats.make(tmp_path, content), space)
    return space["Note"]


@pytest.mark.parametrize(
    ("items", "bad"),
    [
        (text_field(), "x" * 6),
        (text_field(pattern="^a"), "b"),
        ({"type": "integer", "description": "N", "minimum": 1, "maximum": 2}, 3),
    ],
)
def test_tol1_limits_on_list_items_are_kept(
    tmp_path: Path, items: dict[str, Any], bad: object
) -> None:
    with pytest.raises(ValidationError):
        loaded(tmp_path, listing(items)).model_validate({"parts": [bad]})


@pytest.mark.parametrize(
    "content",
    [
        schema(words=text_field(), extra=text_field(default="", minLength=1)),
        schema(extra=text_field(default="c", enum=["a"])),
        schema(words=text_field(pattern="(?=a)b")),
        schema(words=text_field(maxLength="big")),
        schema(list=text_field(), parts=listing(text_field())["properties"]["parts"]),
        schema(words={"type": "string", "description": "D", "enum": [1]}),
        schema(words={"type": "string", "description": "D", "enum": []}),
        schema() | {"required": ["words", "ghost"]},
    ],
)
def test_tol1_a_format_that_would_not_work_is_refused(
    tmp_path: Path, content: dict[str, Any]
) -> None:
    with pytest.raises(formats.SchemaError):
        formats.make(tmp_path, content)


@pytest.mark.parametrize(
    "path",
    [
        "contracts/schemas/homie_note_1.schema.json",
        "contracts/schemas/homie.note.2.json",
        "elsewhere/homie.note.1.schema.json",
    ],
)
def test_tol2_a_format_file_that_would_go_unchecked_is_refused(tmp_path: Path, path: str) -> None:
    project(tmp_path, schema())
    formats.write_all(tmp_path)
    write(tmp_path, {path: json.dumps(schema())})

    assert path in found(Context(tmp_path))


def test_tol1_hand_written_code_in_the_made_folder_is_refused(tmp_path: Path) -> None:
    project(tmp_path, schema())
    formats.write_all(tmp_path)
    write(tmp_path, {"contracts/generated/__init__.py": "x = 1\n"})

    assert "has no format file" in found(Context(tmp_path))


def test_tol2_a_comparison_that_did_not_happen_is_said(tmp_path: Path) -> None:
    project(tmp_path, schema())
    formats.write_all(tmp_path)

    assert "not compared" in formats.check(Context(tmp_path)).examined


INTEGER = {"type": "integer", "description": "N", "minimum": 1, "maximum": 2}


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        (text_field(minLength=2), "x"),
        (text_field(maxLength=2), "xxx"),
        (text_field(pattern="^a"), "b"),
        (INTEGER, 0),
        (INTEGER, 3),
        ({"type": "boolean", "description": "B"}, "yes"),
        ({"type": "array", "description": "L", "maxItems": 1, "items": INTEGER}, [1, 1]),
        ({"type": "array", "description": "L", "minItems": 1, "maxItems": 2, "items": INTEGER}, []),
    ],
)
def test_tol1_each_limit_is_enforced(tmp_path: Path, field: dict[str, Any], bad: object) -> None:
    with pytest.raises(ValidationError):
        loaded(tmp_path, schema(value=field)).model_validate({"value": bad})


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (schema(a=text_field(), b=text_field(default="")), schema(a=text_field())),
        (schema(a=text_field(pattern="a")), schema(a=text_field(pattern="b"))),
        (schema(a=text_field(enum=["a", "b"])), schema(a=text_field(enum=["a"]))),
        (schema(a=INTEGER), schema(a=INTEGER | {"maximum": 1})),
        (schema(a=INTEGER), schema(a=INTEGER | {"minimum": 2})),
    ],
)
def test_tol1_each_kind_of_breaking_change_is_refused(
    tmp_path: Path, old: dict[str, Any], new: dict[str, Any]
) -> None:
    write(tmp_path, {NAME: json.dumps(old)})
    formats.write_all(tmp_path)
    base = new_repo(tmp_path, {})
    write(tmp_path, {NAME: json.dumps(new)})
    formats.write_all(tmp_path)

    assert "CON-1" in found(Context(tmp_path, base))


def test_tol1_a_file_named_in_another_script_is_still_compared(tmp_path: Path) -> None:
    name = "contracts/schemas/homie.यादी.1.schema.json"
    write(tmp_path, {name: json.dumps(schema())})
    formats.write_all(tmp_path)
    base = new_repo(tmp_path, {})
    write(tmp_path, {name: json.dumps(schema(words=text_field(maxLength=4)))})
    formats.write_all(tmp_path)

    assert "CON-1" in found(Context(tmp_path, base))


@pytest.mark.parametrize(
    "content",
    [
        schema(words=text_field(enum=["a"], const="b")),
        listing(text_field(default="a")),
    ],
)
def test_tol1_a_setting_that_would_be_ignored_is_refused(
    tmp_path: Path, content: dict[str, Any]
) -> None:
    with pytest.raises(formats.SchemaError):
        formats.make(tmp_path, content)


def test_tol1_a_checked_message_cannot_be_changed(tmp_path: Path) -> None:
    message = loaded(tmp_path, schema()).model_validate({"words": "a"})

    with pytest.raises(ValidationError):
        message.words = "b"


def test_tol1_a_number_needs_a_range(tmp_path: Path) -> None:
    number = {"type": "number", "description": "N", "maximum": 1}

    with pytest.raises(formats.SchemaError):
        formats.make(tmp_path, schema(value=number))


def test_tol1_two_parts_cannot_share_a_type_name(tmp_path: Path) -> None:
    part: dict[str, Any] = {"type": "object", "description": "P", "properties": {"a": text_field()}}
    part["required"] = ["a"]
    parts = {"type": "array", "description": "L", "maxItems": 1, "items": part}

    with pytest.raises(formats.SchemaError):
        formats.make(tmp_path, schema(parts=parts, parts_item=part))


def test_tol1_a_left_out_part_still_has_its_checked_type(tmp_path: Path) -> None:
    part: dict[str, Any] = {
        "type": "object",
        "description": "P",
        "properties": {"kind": text_field()},
        "required": ["kind"],
        "default": {"kind": "a"},
    }
    parts = {"type": "array", "description": "L", "maxItems": 1, "items": text_field()}
    listed: dict[str, Any] = parts | {"items": {k: v for k, v in part.items() if k != "default"}}
    listed["default"] = [{"kind": "b"}]

    message = loaded(tmp_path, schema(one=part, many=listed)).model_validate({})

    assert (message.one.kind, message.many[0].kind) == ("a", "b")

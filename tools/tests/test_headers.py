"""C headers made from the format files."""

import json
import runpy
import subprocess
from pathlib import Path
from typing import Any

import pytest

from tools.checks import formats, headers, native
from tools.checks.result import Context
from tools.tests.helpers import write

NAME = "contracts/schemas/homie.note.1.schema.json"
HEADER = "contracts/generated/homie_note_1.h"


def text(**more: Any) -> dict[str, Any]:
    return {"type": "string", "description": "Some words", "maxLength": 5} | more


def schema(**fields: dict[str, Any]) -> dict[str, Any]:
    fields = fields or {"words": text()}
    return {
        "title": "Note",
        "description": "A note",
        "type": "object",
        "properties": fields,
        "required": [name for name, field in fields.items() if "default" not in field],
    }


def defined(made: str) -> dict[str, str]:
    lines = [line.split(" ", 2) for line in made.splitlines() if line.startswith("#define ")]
    return {name: value for _, name, value in lines}


def project(tmp_path: Path, header: str | None = None) -> Context:
    """A format with its made Python and, if given, a header beside it."""
    write(tmp_path, {NAME: json.dumps(schema())})
    formats.write_all(tmp_path)
    return Context(tmp_path if header is None else write(tmp_path, {HEADER: header}))


def found(context: Context) -> str:
    return "\n".join(map(str, formats.check(context).findings))


def test_tol1_a_header_holds_each_name_limit_and_fixed_value() -> None:
    part = {
        "type": "object",
        "description": "One part",
        "properties": {"kind": text(enum=["mic", "big-screen"]), "level": text(minLength=2)},
        "required": ["kind", "level"],
    }
    fields: dict[str, dict[str, Any]] = {
        "format": text(const="homie.note/1"),
        "size": {"type": "integer", "description": "Size", "minimum": -1, "maximum": 9},
        "on": {"type": "boolean", "description": "On", "default": False},
        "sure": {"type": "boolean", "description": "Sure", "const": True},
        "step": {"type": "integer", "description": "Step", "enum": [1, 2]},
        "parts": {
            "type": "array",
            "description": "Parts",
            "minItems": 1,
            "maxItems": 4,
            "items": part,
        },
        "tags": {"type": "array", "description": "Tags", "maxItems": 3, "items": text()},
    }

    assert defined(headers.make("HOMIE_NOTE_1", schema(**fields))) == {
        "HOMIE_NOTE_1_FORMAT": '"format"',
        "HOMIE_NOTE_1_FORMAT_IS": '"homie.note/1"',
        "HOMIE_NOTE_1_SIZE": '"size"',
        "HOMIE_NOTE_1_SIZE_MIN": "(-1)",
        "HOMIE_NOTE_1_SIZE_MAX": "9",
        "HOMIE_NOTE_1_ON": '"on"',
        "HOMIE_NOTE_1_SURE": '"sure"',
        "HOMIE_NOTE_1_SURE_IS": "1",
        "HOMIE_NOTE_1_STEP": '"step"',
        "HOMIE_NOTE_1_STEP_IS_1": "1",
        "HOMIE_NOTE_1_STEP_IS_2": "2",
        "HOMIE_NOTE_1_PARTS": '"parts"',
        "HOMIE_NOTE_1_PARTS_MIN_ITEMS": "1",
        "HOMIE_NOTE_1_PARTS_MAX_ITEMS": "4",
        "HOMIE_NOTE_1_PARTS_ITEM_KIND": '"kind"',
        "HOMIE_NOTE_1_PARTS_ITEM_KIND_IS_MIC": '"mic"',
        "HOMIE_NOTE_1_PARTS_ITEM_KIND_IS_BIG_SCREEN": '"big-screen"',
        "HOMIE_NOTE_1_PARTS_ITEM_LEVEL": '"level"',
        "HOMIE_NOTE_1_PARTS_ITEM_LEVEL_MIN_CHARS": "2",
        "HOMIE_NOTE_1_PARTS_ITEM_LEVEL_MAX_CHARS": "5",
        "HOMIE_NOTE_1_TAGS": '"tags"',
        "HOMIE_NOTE_1_TAGS_MAX_ITEMS": "3",
        "HOMIE_NOTE_1_TAGS_ITEM_MAX_CHARS": "5",
    }


def test_tol1_the_compiler_accepts_a_header_and_its_values(tmp_path: Path) -> None:
    words = text(enum=['say "a\\b"', "50% /* so */"])
    size = {"type": "integer", "description": "Size", "minimum": -5, "maximum": 2**40}
    header = headers.make("HOMIE_NOTE_1", schema(words=words, size=size))
    code = """#include "note.h"
#include <string.h>
int main(void) {
    return strcmp(HOMIE_NOTE_1_WORDS_IS_SAY_A_B, "say \\"a\\\\b\\"") != 0
        || strcmp(HOMIE_NOTE_1_WORDS_IS_50_SO, "50% /* so */") != 0
        || 3 - HOMIE_NOTE_1_SIZE_MIN != 8 || HOMIE_NOTE_1_SIZE_MAX != 1099511627776;
}
"""
    write(tmp_path, {"note.h": header, "note.c": code})
    flags = ["-std=c17", "-Wall", "-Wextra", "-Werror", "-o", "note", "note.c"]

    subprocess.run([native.COMPILER, *flags], cwd=tmp_path, check=True)
    assert subprocess.run([str(tmp_path / "note")], check=False).returncode == 0


@pytest.mark.parametrize(
    "fields",
    [
        {"size": text(), "size_max_chars": text()},
        {"words": text(enum=["a-b", "a_b"])},
        {"words": text(enum=["?"])},
    ],
)
def test_tol1_two_values_with_one_name_or_none_are_refused(
    fields: dict[str, dict[str, Any]],
) -> None:
    with pytest.raises(headers.SchemaError, match="name"):
        headers.make("HOMIE_NOTE_1", schema(**fields))


@pytest.mark.parametrize("word", ["दूध", "two\nlines", "what??/"])
def test_tol1_a_word_that_c_would_read_differently_is_refused(word: str) -> None:
    with pytest.raises(headers.SchemaError, match="C"):
        headers.make("HOMIE_NOTE_1", schema(words=text(const=word)))


def test_tol1_a_header_must_match_its_format_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert formats.check(project(tmp_path)).passed, "a format no patch uses needs no header"

    assert HEADER in found(project(tmp_path, "#pragma once\n"))

    # An empty file with its name asks the tool for the header.
    context = project(tmp_path, "")
    assert HEADER in found(context)
    monkeypatch.chdir(tmp_path)
    runpy.run_module("tools.checks.formats", run_name="__main__")
    assert '"words"' in (tmp_path / HEADER).read_text()
    assert formats.check(context).passed


def test_tol1_a_header_without_a_format_is_refused(tmp_path: Path) -> None:
    context = project(tmp_path)
    write(tmp_path, {"contracts/generated/homie_gone_1.h": "#pragma once\n"})

    assert "homie_gone_1.h: has no format file" in found(context)


def test_tol1_a_format_that_cannot_become_a_header_is_reported(tmp_path: Path) -> None:
    write(tmp_path, {NAME: json.dumps(schema(words=text(const="दूध"))), HEADER: ""})

    assert "GEN-1" not in found(Context(tmp_path))
    assert "SCH-1" in found(Context(tmp_path))

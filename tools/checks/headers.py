"""The C header for one message format: its names, limits and fixed values."""

import json
import re
from typing import Any

Schema = dict[str, Any]
# Schema word -> the end of the name that holds it. JSON counts characters, not bytes.
LIMITS = {
    "minLength": "MIN_CHARS",
    "maxLength": "MAX_CHARS",
    "minItems": "MIN_ITEMS",
    "maxItems": "MAX_ITEMS",
    "minimum": "MIN",
    "maximum": "MAX",
}
HEAD = "/* Made from a format file by tools/checks/formats.py. Do not edit. */\n#pragma once\n\n"


class SchemaError(ValueError):
    """A format file says something we can't turn into checked code."""


def _word(value: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", value.upper()).strip("_")


def _value(value: Any) -> str:
    """A fixed value as C writes it."""
    if isinstance(value, str):
        if not value.isascii() or not value.isprintable() or "??" in value:
            raise SchemaError(f"C would read {value!r} differently")
        return json.dumps(value)
    number = repr(int(value) if isinstance(value, bool) else value)
    return f"({number})" if number.startswith("-") else number


def _add(names: dict[str, str], name: str, value: str) -> None:
    if name in names:
        raise SchemaError(f"two values would get the name {name}")
    names[name] = value


def _node(names: dict[str, str], at: str, node: Schema) -> None:
    """Everything one field allows, under the name it has so far."""
    if "const" in node:
        _add(names, f"{at}_IS", _value(node["const"]))
    for choice in node.get("enum", []):
        if not (word := _word(str(choice))):
            raise SchemaError(f"{choice!r} leaves nothing to make a name from")
        _add(names, f"{at}_IS_{word}", _value(choice))
    for word, end in LIMITS.items():
        if word in node and not {"const", "enum"} & set(node):
            _add(names, f"{at}_{end}", _value(node[word]))
    for name, child in node.get("properties", {}).items():
        field = f"{at}_{_word(name)}"
        _add(names, field, _value(name))
        _node(names, field, child)
    if "items" in node:
        _node(names, f"{at}_ITEM", node["items"])


def make(prefix: str, schema: Schema) -> str:
    """The header for one format file. Every name in it starts with the prefix."""
    names: dict[str, str] = {}
    _node(names, prefix, schema)
    return HEAD + "".join(f"#define {name} {value}\n" for name, value in names.items())

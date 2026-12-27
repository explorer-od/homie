"""Looks at the values that pass between parts: their format, and what a part changed."""

import re
from collections.abc import Iterator
from typing import Any, TypeIs

MANY = 3
"""A value that is seen in this many steps can be followed."""
SHORT = 3
SHOWN = 8
KINDS: dict[str, Any] = {
    "string": str,
    "boolean": bool,
    "integer": int,
    "number": (int, float),
    "array": list,
}

type Data = dict[str, Any]
"""A table of plain values, as JSON has it."""


def is_table(value: object) -> TypeIs[Data]:
    """Whether a value is a table."""
    return isinstance(value, dict)


def is_list(value: object) -> TypeIs[list[Any]]:
    """Whether a value is a list."""
    return isinstance(value, list)


def leaves(value: object, name: str = "") -> Iterator[tuple[str, object]]:
    """Every plain value inside a value, with the name it stands under."""
    if is_table(value):
        for key, inner in value.items():
            if key != "$type":
                yield from leaves(inner, key)
    elif is_list(value):
        for inner in value:
            yield from leaves(inner, name)
    elif value not in (None, ""):
        yield name, value


def limit(field: Data) -> str:
    """What a format allows for a field, in words."""
    out: list[Any] = []
    if "const" in field:
        out.append(f"always {field['const']}")
    if "enum" in field:
        out.append("one of " + ", ".join(map(str, field["enum"])))
    for low, high, what in (
        ("minLength", "maxLength", " characters"),
        ("minItems", "maxItems", " items"),
        ("minimum", "maximum", ""),
    ):
        if low in field and high in field:
            out.append(f"{field[low]} to {field[high]}{what}")
        elif high in field:
            out.append(f"at most {field[high]}{what}")
        elif low in field:
            out.append(f"at least {field[low]}{what}")
    if "pattern" in field:
        out.append(f"written like {field['pattern']}")
    return "; ".join(out)


def wrong(field: Data, value: Any) -> str:
    """What a value breaks in its format, or nothing."""
    kind = KINDS.get(field.get("type", ""))
    size = len(value) if isinstance(value, str) or is_list(value) else value
    low = field.get("minLength", field.get("minItems", field.get("minimum")))
    high = field.get("maxLength", field.get("maxItems", field.get("maximum")))
    if kind and not isinstance(value, kind):
        return f"it is no {field['type']}"
    faults = (
        ("const" in field and value != field.get("const"), f"it must be {field.get('const')}"),
        (
            "enum" in field and value not in field.get("enum", []),
            "it is none of the allowed values",
        ),
        (low is not None and size < low, f"it is under {low}"),
        (high is not None and size > high, f"it is over {high}"),
        (not re.search(field.get("pattern", ""), str(value)), "it has another form"),
    )
    return next((says for broken, says in faults if broken), "")


def held(contract: Data, value: Data) -> list[Data]:
    """A message next to its format: each field, what it may be, what it is, and whether it fits."""
    out: list[Any] = []
    for name, field in contract["properties"].items():
        given = name in value
        bad = wrong(field, value[name]) if given else "it is missing"
        if not given and name not in contract["needed"]:
            bad = ""
        row = {"name": name, "says": field.get("description", ""), "type": field.get("type", "")}
        out.append(
            {**row, "limit": limit(field), "given": given, "value": value.get(name), "bad": bad}
        )
    return out


def change(got: object, gave: object) -> dict[str, list[Any]]:
    """What a part made of what it got: what is new, other, the same, and left out."""
    before, after = dict(leaves(got)), dict(leaves(gave))
    whole = [(n, v) for n, v in before.items() if isinstance(v, str)]
    out: dict[str, list[Any]] = {"added": [], "changed": [], "kept": [], "left": []}
    for name, value in after.items():
        if before.get(name) == value:
            out["kept"].append([name, value])
        elif name in before:
            out["changed"].append([name, before[name], value])
        else:
            text = str(value)
            same = [n for n, v in whole if len(text) >= SHORT and v == text]
            part = [n for n, v in whole if len(text) >= SHORT and text in v]
            source = f"was {same[0]}" if same else f"out of {part[0]}" if part else ""
            out["added"].append([name, value, source])
    out["left"] = [[n, v] for n, v in before.items() if n not in after]
    return out


def follow(steps: list[Data], sent: object) -> list[Data]:
    """The values that travel furthest, and the names they have in each step."""
    where: dict[str, dict[int, dict[str, list[Any]]]] = {}
    for step in steps:
        for side in ("got", "gave"):
            for name, value in leaves(step.get(side)):
                if isinstance(value, str) and len(value) > SHORT and name != "format":
                    names = where.setdefault(value, {}).setdefault(
                        step["n"], {"got": [], "gave": []}
                    )
                    if name not in names[side]:
                        names[side].append(name)
    said = " ".join(str(v) for _, v in leaves(sent))
    far = [v for v, at in where.items() if len(at) >= MANY]
    far.sort(key=lambda v: (v not in said, -len(where[v])))
    return [{"value": v, "steps": where[v]} for v in far[:SHOWN]]

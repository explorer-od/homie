"""How a page looks: look.toml here, changed by a project's own. It never changes what is said."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from tellback.data import Data, is_table

DEFAULTS = Path(__file__).with_name("look.toml")
CHOICES = {"base": ("light", "dark")}
LIMITS = {"text.size": (12, 24)}
FONT = re.compile(r"[\w ,-]+")
COLOUR = re.compile(r"#[0-9a-f]{6}")
READ_ON = [
    ("ink", "page"),
    ("ink", "wash"),
    ("ink", "box"),
    ("soft", "page"),
    ("soft", "wash"),
    ("soft", "box"),
    ("main", "page"),
    ("main", "main_wash"),
    ("good", "good_wash"),
    ("warn", "warn_wash"),
    ("bad", "bad_wash"),
    ("ink", "good_wash"),
    ("ink", "warn_wash"),
]
DARK = 0.04045
ENOUGH = 4.5  # the contrast that WCAG 2 asks for between text and what is behind it


def _light(colour: str) -> float:
    parts = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (p / 12.92 if p <= DARK else ((p + 0.055) / 1.055) ** 2.4 for p in parts)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(one: str, other: str) -> float:
    """How far apart two colours are, from 1 to 21."""
    dark, light = sorted((_light(one), _light(other)))
    return (light + 0.05) / (dark + 0.05)


def _wrong(key: str, value: object) -> str:
    """What is wrong with one value, or nothing."""
    if key in CHOICES:
        return "" if value in CHOICES[key] else f"use one of: {', '.join(CHOICES[key])}"
    if key in LIMITS:
        low, high = LIMITS[key]
        return (
            ""
            if isinstance(value, int | float)
            and not isinstance(value, bool)
            and low <= value <= high
            else f"use a number from {low} to {high}"
        )
    if key.startswith("colours."):
        return (
            ""
            if isinstance(value, str) and COLOUR.fullmatch(value)
            else 'write it like "#1b2330", in small letters'
        )
    return (
        ""
        if isinstance(value, str) and FONT.fullmatch(value)
        else "use only font names, with commas between them"
    )


def look(path: Path) -> tuple[Data, list[str]]:
    """The whole look, and what is wrong in the project's own file. A wrong line changes nothing."""
    whole = tomllib.loads(DEFAULTS.read_text(encoding="utf-8"))
    if not path.is_file():
        return whole, []
    try:
        own = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        return whole, [f"{path.name} can't be read: {error}"]
    bad: list[str] = []

    def mix(into: Data, given: Data, before: str) -> None:
        for name, value in given.items():
            key = before + name
            if name not in into:
                bad.append(
                    f"{path.name}: there is no setting {key}. Choose from: {', '.join(into)}"
                )
            elif is_table(into[name]) and is_table(value):
                mix(into[name], value, key + ".")
            elif (why := _wrong(key, value)) or is_table(into[name]):
                bad.append(
                    f"{path.name}: {key} is {value!r}. Fix: {why or 'it holds settings of its own'}"
                )
            else:
                into[name] = value

    mix(whole, own, "")
    colours = whole["colours"][whole["base"]]
    for text, behind in READ_ON:
        if (got := contrast(colours[text], colours[behind])) < ENOUGH:
            bad.append(
                f"{path.name}: {text} on {behind} is hard to read ({got:.1f}, needs {ENOUGH}). "
                "Fix: move the two colours further apart"
            )
    return whole, bad


def css(whole: Data) -> str:
    """The look as values that the page's own style uses."""
    own = {
        **whole["colours"][whole["base"]],
        "font": whole["text"]["font"],
        "code": whole["text"]["code"],
        "size": f"{whole['text']['size']}px",
    }
    return f"color-scheme: {whole['base']}; " + "; ".join(
        f"--{k.replace('_', '-')}: {v}" for k, v in own.items()
    )

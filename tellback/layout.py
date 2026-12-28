"""The order and the names of what a page shows: page.toml here, changed by a project's own.

What doesn't agree, what the page rests on and the health of the parts always stay on it.
"""

import tomllib
from pathlib import Path
from typing import Any

from tellback.data import Data, is_list
from tellback.kit import using
from tellback.own import settings

DEFAULTS = Path(__file__).with_name("page.toml")
STAY = {
    "home": ("agree", "stands"),
    "views": ("home", "health"),
    "lenses": ("proven",),
    "walk.details": ("log",),
}
CHOICES = {"walk.steps": ("main", "every")}
MOST = 20


def wrong(key: str, usual: Any, value: object) -> str:
    """What is wrong with one setting, or nothing."""
    if is_list(usual):
        return _wrong_list(key, usual, value)
    if key in CHOICES:
        return "" if value in CHOICES[key] else f"must be one of: {', '.join(CHOICES[key])}"
    if isinstance(usual, int):
        fits = type(value) is int and 0 <= value <= MOST
        return "" if fits else f"must be a number from 0 to {MOST}"
    return "" if isinstance(value, str) else "must be text"


def _wrong_list(key: str, usual: list[str], value: object) -> str:
    """What is wrong with an order, or nothing."""
    if not is_list(value) or not all(isinstance(x, str) for x in value):
        return "must be a list of names"
    if other := [x for x in value if x not in usual]:
        return f"has {other[0]}, and there is no {other[0]}. Choose from: {', '.join(usual)}"
    gone = [x for x in STAY.get(key, ()) if x not in value]
    if gone:
        return f"{', '.join(gone)} can't be left out"
    return "" if value else "needs at least one"


def layout(root: Path) -> tuple[Data, list[str]]:
    """What a page shows in which order, and what is wrong in the project's own file."""
    lists = root / ".tellback/languages.toml"
    known = tomllib.loads(lists.read_text(encoding="utf-8")) if lists.is_file() else {}
    test = next((x["test"] for x in known.values() if "test" in x), "")
    whole, bad = settings(DEFAULTS, root / ".tellback/page.toml", wrong, using(root)[0])
    whole["commands"]["test"] = whole["commands"]["test"] or test.replace("{tests}", "{test}")
    return whole, bad

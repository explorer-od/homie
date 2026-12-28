"""The order and the names of what a page shows: page.toml here, changed by a project's own.

What doesn't agree, what the page rests on and the health of the parts always stay on it.
"""

import tomllib
from pathlib import Path
from typing import Any

from tellback.data import Data, is_list
from tellback.own import settings

DEFAULTS = Path(__file__).with_name("page.toml")
STAY = {"home": ("agree", "stands"), "views": ("home", "health")}


def wrong(key: str, usual: Any, value: object) -> str:
    """What is wrong with one setting, or nothing."""
    if not is_list(usual):
        return "" if isinstance(value, str) else "must be text"
    if not is_list(value) or not all(isinstance(x, str) for x in value):
        return "must be a list of names"
    if other := [x for x in value if x not in usual]:
        return f"has {other[0]}, and there is no {other[0]}. Choose from: {', '.join(usual)}"
    gone = [x for x in STAY[key] if x not in value]
    return f"{', '.join(gone)} can't be left out" if gone else ""


def layout(root: Path) -> tuple[Data, list[str]]:
    """What a page shows in which order, and what is wrong in the project's own file."""
    lists = root / ".tellback/languages.toml"
    known = tomllib.loads(lists.read_text(encoding="utf-8")) if lists.is_file() else {}
    test = next((x["test"] for x in known.values() if "test" in x), "")
    whole, bad = settings(DEFAULTS, root / ".tellback/page.toml", wrong)
    whole["commands"]["test"] = whole["commands"]["test"] or test.replace("{tests}", "{test}")
    return whole, bad

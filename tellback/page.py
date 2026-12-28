"""Puts what was read and recorded into one page, a single file that needs nothing else."""

import json
import re
from html import escape
from pathlib import Path

from tellback.data import Data
from tellback.kit import drawings, using
from tellback.look import css, look
from tellback.pack import pack

HERE = Path(__file__).parent
STYLES = ("page", "picture", "walk", "review", "plan", "kit")
SCRIPTS = [
    "values",
    "map",
    "line",
    "walk",
    "picture",
    "home",
    "health",
    "plan",
    "tests",
    "review",
    "walks",
    "kit",
    "find",
]


def icons(root: Path, kit: Data) -> dict[str, str]:
    """The drawings that come with Tellback, the toolkit's, and the project's own."""
    return drawings(root, kit)[0]


def page(root: Path, told: Data) -> tuple[str, list[str]]:
    """The finished page, and what is wrong with the project's own look."""
    kit, _ = using(root)
    whole, bad = look(root / ".tellback/look.toml", kit)
    small = pack({**told, "icons": icons(root, kit), "look": whole})
    data = json.dumps(small, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("<", "\\u003c")
    text = (HERE / "page.html").read_text(encoding="utf-8")
    style = "".join((HERE / f"{x}.css").read_text(encoding="utf-8") for x in STYLES)
    text = text.replace("/*STYLE*/", style).replace("/*LOOK*/", css(whole))
    for name in SCRIPTS:
        own = (HERE / f"{name}.js").read_text(encoding="utf-8")
        text = text.replace(f"/*{name.upper()}*/", own)
    text = re.sub(
        r"<title>.*?</title>", lambda _: f"<title>{escape(told['name'])}, told back</title>", text
    )
    return text.replace("/*DATA*/", data), bad

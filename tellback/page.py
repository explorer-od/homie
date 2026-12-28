"""Puts what was read and recorded into one page, a single file that needs nothing else."""

import json
import re
import tomllib
from html import escape
from pathlib import Path

from tellback.data import Data
from tellback.look import css, look
from tellback.pack import pack

HERE = Path(__file__).parent


def icons(root: Path) -> dict[str, str]:
    """The drawings that come with Tellback, and the project's own."""
    out: dict[str, str] = {}
    for file in (HERE / "icons.toml", root / ".tellback/icons.toml"):
        if file.is_file():
            out |= tomllib.loads(file.read_text(encoding="utf-8"))
    return out


def page(root: Path, told: Data) -> tuple[str, list[str]]:
    """The finished page, and what is wrong with the project's own look."""
    whole, bad = look(root / ".tellback/look.toml")
    small = pack({**told, "icons": icons(root)})
    data = json.dumps(small, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("<", "\\u003c")
    text = (HERE / "page.html").read_text(encoding="utf-8").replace("/*LOOK*/", css(whole))
    text = text.replace(
        "/*MORE*/",
        "".join((HERE / f"{x}.css").read_text(encoding="utf-8") for x in ("review", "plan")),
    )
    for name in ("health", "plan", "tests", "review", "walks", "find"):
        own = (HERE / f"{name}.js").read_text(encoding="utf-8")
        text = text.replace(f"/*{name.upper()}*/", own)
    text = re.sub(
        r"<title>.*?</title>", lambda _: f"<title>{escape(told['name'])}, told back</title>", text
    )
    return text.replace("/*DATA*/", data), bad

"""A small shop that has nothing to do with the project around it, to try Tellback on."""

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from tellback.data import Data
from tellback.live import Live

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    ".tellback/languages.toml": """
[python]
files = [".py"]
record = "python -m tellback.record . {tests}"
reach = "python -m tellback.reach . {tests}"
test = "python -m pytest -x -q -p no:cacheprovider --tb=no {tests}"
suite = ["test_shop.py"]
""",
    ".tellback/types.toml": """
[saves]
files = ["shop.py"]
names = ["keep"]
[claims]
made_by = ["keep"]
value = "tea"
changed = ["done"]
unchanged = ["failed"]
[kinds.works]
status = ["done"]
means = "Sold"
[kinds.breaks]
status = ["failed"]
means = "Not sold"
""",
    "prices.json": '{"tea": 2}',
    "shop.py": '''
"""Sells tea."""
import json
from pathlib import Path

SOLD = []
MAX_CUPS = 5


def keep(tea):
    """Write down what was sold."""
    SOLD.append(tea)


def sell(cups):
    """Sell some cups of tea."""
    if cups > MAX_CUPS:
        return {"status": "failed", "total": 0}
    if cups < 0:
        raise ValueError("no such number of cups")
    keep(cups)
    return {"status": "done", "total": cups * json.loads(Path("prices.json").read_text())["tea"]}


def sold():
    """Say what was sold."""
    return list(SOLD)
''',
    "test_shop.py": '''
"""Somebody buys tea.

Scenario: tea
"""
from shop import SOLD, sell, sold


def test_too_many():
    """More than the pot holds.

    Kind: breaks
    """
    SOLD.clear()
    assert sell(9)["status"] == "failed"
    assert sold() == []


def test_two():
    """Two cups.

    Kind: works
    """
    SOLD.clear()
    assert sell(2)["total"] == 4
    assert sold() == [2]
''',
}


type Play = Callable[..., list[Data]]
"""Runs a program that plays tests, right here, and gives every line that it sends."""


def quiet(*_: object) -> None:
    """Hear nothing."""


def change(file: Path, was: str, now: str) -> None:
    text = file.read_text("utf-8")
    assert was in text
    file.write_text(text.replace(was, now), "utf-8")


def routes(live: Live) -> list[Data]:
    return live.news()["scenarios"][0]["routes"]


def played(root: Path, tell: Callable[..., Any] = quiet) -> Live:
    live = Live(root, tell)
    assert live.play(live.known()) == ""
    return live


def tellback(*words: str, at: Path) -> subprocess.CompletedProcess[str]:
    command = [sys.executable, "-m", "tellback", *words, "--project", str(at)]
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)

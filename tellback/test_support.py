"""A small shop that has nothing to do with the project around it, to try Tellback on."""

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from queue import SimpleQueue
from threading import Thread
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

RULES = """
# shop

Sells tea.

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| TEA-1 | Nobody gets more than the pot holds. | Ask for too much |
| TEA-2 | What was sold is written down. | Look afterwards |
"""
MARKERS = """
[pytest]
markers =
    proves(rule, kind): what it tries to break
    still_works(rule): what goes on working
"""

TILL = '''
"""Keeps what each guest ordered, in a file of their own."""
import os
import socket
from pathlib import Path


class Till:
    def __init__(self, folder, meanwhile=lambda: None):
        self.folder, self.meanwhile = Path(folder), meanwhile

    def add(self, guest, order, *, within=2.0):
        self.meanwhile()
        with (self.folder / guest).open("a") as file:
            file.write(f"{order}\\n")

    def read(self, guest, *, within=2.0):
        self.meanwhile()
        return (self.folder / guest).read_text().splitlines()

    def drop(self, guest, order, *, within=2.0):
        kept = [x for x in self.read(guest) if x != order]
        (self.folder / guest).write_text("".join(f"{x}\\n" for x in kept))


def ask(port):
    """Ask the tea house on the other side of the street."""
    try:
        socket.create_connection(("127.0.0.1", port), timeout=2).close()
    except OSError:
        return "closed"
    return "open"


def stop():
    os._exit(1)
'''
RUN = """
owner = ["guest"]
ids = ["order"]
limit = ["within"]
"""


type Play = Callable[..., list[Data]]
"""Runs a program that plays tests, right here, and gives every line that it sends."""


class Watched:
    """Lets a program run in a thread of its own, and hears here of each thing that it does.

    Python tells nobody what a function does that is told about another one. So the recorder is
    called here, with the real frames, while the program waits.
    """

    def __init__(self, hears: Callable[..., Any]) -> None:
        self.hears = hears
        self.asked: SimpleQueue[tuple[Callable[..., Any], tuple[object, ...]] | None] = (
            SimpleQueue()
        )
        self.answered: SimpleQueue[Any] = SimpleQueue()

    def here(self, does: Callable[..., Any], *given: object) -> Any:
        """Have this done where the recorder is called, and wait for the answer."""
        self.asked.put((does, given))
        return self.answered.get()

    def told(self, does: Callable[..., Any]) -> Callable[..., Any]:
        """Something that Python can call at each thing that a program does."""

        def event(*given: object) -> Any:
            more = self.here(does, *given)
            return self.told(more) if more else None

        return event

    def run(self, program: Callable[[], object]) -> None:
        """Run it to its end."""

        def inside() -> None:
            sys.settrace(self.told(self.hears))
            try:
                program()
            finally:
                sys.settrace(None)
                self.asked.put(None)

        thread = Thread(target=inside)
        thread.start()
        while one := self.asked.get():
            does, given = one
            self.answered.put(does(*given))
        thread.join()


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

"""Notes which lines of a project a program runs. Python loads this by itself in every program
that a test starts, because its folder is on PYTHONPATH then. It needs nothing else.
"""

import inspect
import os
import sys
from pathlib import Path
from types import CodeType
from typing import Any

TOOL = 3
OWN = f"{Path(__file__).absolute().parents[1]}/"
FOLDER, ROOT = "TELLBACK_REACH", "TELLBACK_ROOT"


def is_test(path: str) -> bool:
    """Whether a file holds tests, or what tests need."""
    name = path.rsplit("/", 1)[-1]
    return name.startswith("test_") or name == "conftest.py" or "/tests/" in f"/{path}"


def source(path: object, root: str) -> str:
    """The file of the project that is opened here, or nothing. A compiled file means its source."""
    if not isinstance(path, str | bytes) or not (name := os.fsdecode(path)):
        return ""
    name = os.path.normpath(Path.cwd() / name)
    if not name.startswith(root) or name.startswith(OWN):
        return ""
    folder, _, file = name.removeprefix(root).rpartition("/")
    if folder.endswith("__pycache__"):
        folder, file = folder.removesuffix("__pycache__").rstrip("/"), file.split(".")[0] + ".py"
    return "" if folder.startswith((".git", ".venv")) else f"{folder}/{file}".lstrip("/")


def above(steps: int) -> str:
    """The file of the function so many calls up from here."""
    at = inspect.currentframe()
    while at and steps:
        at, steps = at.f_back, steps - 1
    return at.f_code.co_filename if at else ""


def looks(event: str, args: tuple[Any, ...], root: str) -> str:
    """What of the project a program looks at now: a file it opens, or a folder it lists.

    Python itself lists folders to find modules. That doesn't count.
    """
    if event not in ("open", "os.listdir", "os.scandir") or not args:
        return ""
    if event != "open" and above(3).startswith("<frozen"):
        return ""
    return source(args[0], root)


class Watch:
    """Notes each line of the project once, and each error that leaves a function."""

    def __init__(self, root: str, out: int = 0) -> None:
        self.root, self.out = root.rstrip("/") + "/", out
        self.opened: set[str] = set()
        self.clear()
        sys.addaudithook(self.opens)
        if sys.monitoring.get_tool(TOOL) is None:
            sys.monitoring.use_tool_id(TOOL, "tellback")
        events = sys.monitoring.events
        for event, does in (
            (events.LINE, self.line),
            (events.PY_START, self.begins),
            (events.PY_UNWIND, self.fails),
        ):
            sys.monitoring.register_callback(TOOL, event, does)
        self.events = events.LINE | events.PY_START | events.PY_UNWIND

    def clear(self) -> None:
        """Forget everything seen so far."""
        self.lines: dict[str, set[int]] = {}
        self.asked: set[tuple[str, str]] = set()
        self.failed: set[tuple[str, str, str]] = set()

    def opens(self, event: str, args: tuple[Any, ...]) -> None:
        """A file is opened, or a folder is looked through. That is what a run depends on."""
        path = looks(event, args, self.root)
        if path and path not in self.opened:
            self.opened.add(path)
            self.tell("open", path)

    def on(self) -> None:
        """Begin, and look at every line again."""
        sys.monitoring.set_events(TOOL, self.events)
        sys.monitoring.restart_events()

    def off(self) -> None:
        """Stop looking."""
        sys.monitoring.set_events(TOOL, 0)

    def mine(self, code: CodeType) -> str:
        """The file inside the project, or nothing if this code is something else."""
        path = code.co_filename.removeprefix(self.root)
        other = path == code.co_filename or path[0] == "." or "site-packages/" in path
        other = other or code.co_filename.startswith(OWN)
        return "" if other or is_test(path) else path

    def tell(self, *what: object) -> None:
        """Write it down at once, because a test may stop this program at any moment."""
        if self.out:
            os.write(self.out, ("\t".join(map(str, what)) + "\n").encode())

    def line(self, code: CodeType, number: int) -> object:
        """A line runs for the first time."""
        if path := self.mine(code):
            self.lines.setdefault(path, set()).add(number)
            self.tell("line", path, number)
        return sys.monitoring.DISABLE

    def begins(self, code: CodeType, _: int) -> object:
        """A function begins. It matters whether the test itself asked for it."""
        if not (path := self.mine(code)):
            return sys.monitoring.DISABLE
        if is_test(above(3).removeprefix(self.root)):
            self.asked.add((path, code.co_qualname))
        return None

    def fails(self, code: CodeType, _: int, error: BaseException) -> None:
        """An error leaves a function."""
        if path := self.mine(code):
            seen = (path, code.co_qualname, type(error).__name__)
            if seen not in self.failed:
                self.failed.add(seen)
                self.tell("fail", *seen)


if os.environ.get(FOLDER) and __name__ == "sitecustomize":
    file = Path(os.environ[FOLDER]) / str(os.getpid())
    Watch(os.environ[ROOT], os.open(file, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)).on()

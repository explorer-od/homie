"""Notes what the functions of a project do: when each begins and ends, for whom, and each error
where it begins. Python loads this by itself in every program that a tagged test starts, because
its folder is on PYTHONPATH then. It needs nothing else.

A line is a list: ["begin", time, thread, call, call that asked, place, names, limit, things],
["end", time, thread, call, things], ["error", type, place where it began, place that
asked, by hand] or ["over"].
"""

import atexit
import dis
import errno
import inspect
import json
import os
import sys
import threading
import time
from collections.abc import Iterator, Sized
from pathlib import Path
from types import CodeType, FrameType
from typing import Any, cast

TOOL = 4
OWN = f"{Path(__file__).absolute().parents[1]}/"
SETTINGS = "TELLBACK_DEEDS"
"""What a program that is watched gets from the one that starts it, as Deeds takes it."""
BREAKS = {
    errno.ENOSPC,
    errno.EDQUOT,
    errno.EFBIG,
    errno.EIO,
    errno.EROFS,
    errno.ENOMEM,
    errno.EMFILE,
    errno.ENFILE,
    errno.ETIMEDOUT,
    errno.ECONNREFUSED,
    errno.ECONNRESET,
    errno.ECONNABORTED,
    errno.EPIPE,
    errno.EHOSTUNREACH,
    errno.ENETUNREACH,
    errno.ENETDOWN,
}
"""What a system says when something is wrong with it, not that a file isn't there."""

type Line = list[Any]


def above(steps: int) -> FrameType | None:
    """The function that Python was in when it told of something, so many calls up from here."""
    at = inspect.currentframe()
    while at and steps >= 0:
        at, steps = at.f_back, steps - 1
    return at


def many(value: object) -> int:
    """How many things a list or a table holds. Anything else is one thing."""
    return len(cast("Sized", value)) if isinstance(value, list | tuple | dict | set) else 1


class Deeds:
    """Watches this program, and every copy that it makes of itself."""

    def __init__(self, folder: str, root: str, says: dict[str, list[str]]) -> None:
        self.folder, self.root = folder, root.rstrip("/") + "/"
        self.names = {*says.get("owner", []), *says.get("ids", [])}
        self.limits, self.breaks_as = says.get("limit", []), says.get("breaks", [])
        self.kept: list[Line] | None = None
        self.places: dict[CodeType, str] = {}
        self.program, self.out = 0, -1
        # As they are now: a test may break them later, and this has to go on.
        self.open, self.write = os.open, os.write

    def on(self) -> None:
        """Begin to watch."""
        events, watch = sys.monitoring.events, sys.monitoring
        if watch.get_tool(TOOL) is None:
            watch.use_tool_id(TOOL, "tellback deeds")
        for event, does in (
            (events.PY_START, self.begins),
            (events.PY_RETURN, self.returns),
            (events.PY_UNWIND, self.breaks),
            (events.RAISE, self.raises),
        ):
            watch.register_callback(TOOL, event, does)
        watch.set_events(TOOL, events.PY_START | events.PY_RETURN | events.PY_UNWIND | events.RAISE)
        watch.restart_events()

    def off(self) -> None:
        """Stop watching."""
        sys.monitoring.set_events(TOOL, 0)

    def keep(self) -> None:
        """Hold every line of this very program here, so that a full disk can't lose one."""
        self.kept, self.program = [], os.getpid()

    def tell(self, *line: object) -> None:
        """Write a line down at once, because a test may stop this program at any moment."""
        try:
            if self.program != os.getpid():  # just started, or just copied from another one
                flags = os.O_CREAT | os.O_APPEND | os.O_WRONLY
                self.out = self.open(f"{self.folder}/{os.getpid()}", flags, 0o600)
                self.kept, self.program = None, os.getpid()
            if self.kept is None:
                self.write(self.out, (json.dumps(line) + "\n").encode())
            else:
                self.kept.append([*line])
        except OSError:  # the test took the disk away from this program
            return

    def place(self, code: CodeType) -> str:
        """The file and the name of a function of the project, or nothing for any other."""
        if code not in self.places:
            path = code.co_filename.removeprefix(self.root)
            other = path == code.co_filename or path.startswith(".") or "site-packages/" in path
            other = other or code.co_filename.startswith(OWN)
            self.places[code] = "" if other else f"{path}::{code.co_qualname}"
        return self.places[code]

    def given(self, frame: FrameType) -> Iterator[tuple[str, Any]]:
        """What a call is given, and what stands inside that, each by its name."""
        code = frame.f_code
        for name in code.co_varnames[: code.co_argcount + code.co_kwonlyargcount]:
            value = frame.f_locals.get(name)
            yield name, value
            if name not in {"self", "cls"}:
                inside = getattr(value, "__dict__", None)
                yield from inside.items() if isinstance(inside, dict) else ()

    def asker(self, frame: FrameType | None) -> FrameType | None:
        """The nearest call of the project's own code, from here up."""
        while frame and not self.place(frame.f_code):
            frame = frame.f_back
        return frame

    def begins(self, code: CodeType, _: int) -> object:
        """A function begins."""
        frame, limit, things = above(1), None, 1
        if not (place := self.place(code)) or not frame:
            return sys.monitoring.DISABLE
        names: dict[str, list[str]] = {}
        for name, value in self.given(frame):
            if name in self.names and isinstance(value, str) and value:
                names.setdefault(name, []).append(value)
            if name in self.limits and isinstance(value, int | float):
                limit = value
            if name != "self":
                things = max(things, many(value))
        asker = self.asker(frame.f_back)
        call = (threading.get_ident(), id(frame), id(asker) if asker else 0)
        self.tell("begin", time.monotonic(), *call, place, names, limit, things)
        return None

    def returns(self, code: CodeType, _: int, value: object) -> object:
        """A function gives its answer."""
        if not self.place(code):
            return sys.monitoring.DISABLE
        self.tell("end", time.monotonic(), threading.get_ident(), id(above(1)), many(value))
        return None

    def breaks(self, code: CodeType, _: int, __: BaseException) -> None:
        """An error leaves a function."""
        if self.place(code):
            self.tell("end", time.monotonic(), threading.get_ident(), id(above(1)), 0)

    def broken(self, error: BaseException) -> str:
        """The name of an error that says that the system, or something far away, is broken."""
        kind = type(error)
        name = f"{kind.__module__}.{kind.__qualname__}".removeprefix("builtins.")
        real = isinstance(error, ConnectionError | TimeoutError) or name in self.breaks_as
        real = real or (isinstance(error, OSError) and error.errno in BREAKS)
        return name if real else ""

    def raises(self, code: CodeType, at: int, error: BaseException) -> None:
        """An error is in a function. It is told once, where it begins."""
        if not (name := self.broken(error)):
            return
        first = error.__traceback__ is None or error.__traceback__.tb_next is None
        if first and (asked := self.asker(above(1))):
            by_hand = dis.opname[code.co_code[at]] == "RAISE_VARARGS"
            self.tell("error", name, self.place(code), self.place(asked.f_code), by_hand)


if os.environ.get(SETTINGS) and __name__ == "sitecustomize":
    deeds = Deeds(*json.loads(os.environ[SETTINGS]))
    atexit.register(deeds.tell, "over")
    deeds.on()

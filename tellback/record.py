"""Plays tests and tells what really happens: calls, values, checks, state and log lines.

    python -m tellback.record PROJECT TEST...

A line of its output that starts with MARK is JSON: {"started": test}, {"at": place} while a
test is running, or {"done": recording}. Any language can have such a program; the rest of
Tellback only reads these lines.

Only the test itself is recorded, not its fixtures: what happens before belongs in a fixture.
Nothing in the project is changed. Keys and passwords are taken out before anything leaves this
program.
"""

import ast
import contextlib
import contextvars
import dis
import json
import logging
import os
import shutil
import sys
import tempfile
import threading
import time
import tomllib
from collections.abc import Callable, Generator
from fnmatch import fnmatch
from pathlib import Path
from types import FrameType
from typing import Any

import pytest

from tellback.child.sitecustomize import is_test, looks
from tellback.data import Data
from tellback.taken import Taken

LEAVES, WAITS = {"RETURN_VALUE", "RETURN_CONST"}, {"YIELD_VALUE", "RESUME"}
SETTLE, PAUSE = 1.0, 0.02  # seconds that a log may take to reach its file, and between looks
MARK = "::tellback:: "
OWN = f"{Path(__file__).resolve().parent}/"
BEAT = 0.05
"""How often, in seconds, a running test says where it is."""
type TraceFunction = Callable[[FrameType, str, Any], TraceFunction | None]

INSIDE: contextvars.ContextVar[Data | None] = contextvars.ContextVar("inside", default=None)
"""The call that is running here. Python copies it into every task that a call starts."""

BUSY = threading.local()
"""Marks a thread in which the recorder itself is at work. The other threads are still watched."""


@contextlib.contextmanager
def alone() -> Generator[None]:
    """Look at a value without recording what that runs in this thread."""
    BUSY.now = True
    try:
        yield
    finally:
        del BUSY.now


OUT = os.fdopen(os.dup(1), "w", encoding="utf-8")
"""The output as it was before pytest began to catch it, so that a running test can be followed."""


def send(line: Data) -> None:
    """Write one line for the program that started this one."""
    OUT.write(f"\n{MARK}{json.dumps(line, ensure_ascii=False)}\n")
    OUT.flush()


class Recorder:
    """Watches one test at a time."""

    def __init__(self, root: Path) -> None:
        self.root, self.start = root, f"{root}/"
        self.on, self.lock = False, threading.Lock()
        self.asks: dict[str, dict[int, list[tuple[str, list[str]]]]] = {}
        self.taken = Taken()
        self.used: set[str] = set()
        self.log = self.settings().get("logs", {})
        self.logs: dict[str, None] = {}
        self.aside: list[str] = []
        self.before, self.piece = 0, ""
        self.out, self.err = sys.stdout, sys.stderr
        self.clear()

    def settings(self) -> Data:
        """What the project says about its log: the files, and the function that writes a line."""
        file = self.root / ".tellback/types.toml"
        return tomllib.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}

    def clear(self) -> None:
        """Start with an empty recording."""
        self.calls: list[Data] = []
        self.proved: list[Data] = []
        self.order = 0
        self.frames: dict[int, Data] = {}
        self.begun = self.told = time.perf_counter()

    # ---- the checks of a file: the line of each "if", and the simple values it looks at

    def checks(self, path: str) -> dict[int, list[tuple[str, list[str]]]]:
        """The line of each “if” in a file, with the simple values that it looks at."""
        if path not in self.asks:
            found: dict[int, list[tuple[str, list[str]]]] = {}
            for node in ast.walk(ast.parse((self.root / path).read_text(encoding="utf-8"))):
                if isinstance(node, ast.If):
                    called = {id(x.func) for x in ast.walk(node.test) if isinstance(x, ast.Call)}
                    simple = [
                        x
                        for x in ast.walk(node.test)
                        if isinstance(x, ast.Attribute | ast.Name) and isinstance(x.ctx, ast.Load)
                    ]
                    inner = {id(x.value) for x in simple if isinstance(x, ast.Attribute)}
                    wanted = {ast.unparse(x) for x in simple if id(x) not in called | inner}
                    found[node.lineno] = [
                        (text, text.split("."))
                        for text in wanted
                        if all(part.isidentifier() for part in text.split("."))
                    ]
            self.asks[path] = found
        return self.asks[path]

    # ---- watching

    def parent(self, frame: FrameType) -> Data | None:
        """The call that asked for this one: on the stack, or else the one that started the task."""
        back = frame.f_back
        while back:
            if id(back) in self.frames:
                return self.frames[id(back)]
            back = back.f_back
        return INSIDE.get()

    def called(self, frame: FrameType, event: str, _: object) -> TraceFunction | None:
        """Python calls this for every function that starts."""
        code = frame.f_code
        path = code.co_filename.removeprefix(self.start)
        if (
            event != "call"
            or not self.on
            or vars(BUSY)
            or path == code.co_filename
            or code.co_filename.startswith(OWN)
        ):
            return None
        name = code.co_qualname
        if (
            is_test(path)
            or "<" in name.split(".")[-1]
            or name.split(".")[-1].startswith("__")
            or "site-packages" in path
        ):
            return None
        if id(frame) in self.frames:  # a call that waited goes on
            INSIDE.set(self.frames[id(frame)])
            return self.follow(self.frames[id(frame)], path)
        with alone():
            names = code.co_varnames[: code.co_argcount + code.co_kwonlyargcount]
            given = {
                n: self.taken.plain(frame.f_locals[n], n)
                for n in names
                if n not in {"self", "cls"} and n in frame.f_locals
            }
            above, now = self.parent(frame), time.perf_counter()
            call: Data = {
                "n": 0,
                "parent": above["n"] if above else None,
                "fn": name,
                "file": path,
                "line": code.co_firstlineno,
                "at": now - self.begun,
                "args": given,
                "ran": [],
                "saw": {},
                "log": [],
                "gaps": [],
                "was": self.taken.state(frame),
            }
            with self.lock:
                call["n"] = len(self.calls)
                self.calls.append(call)
                self.frames[id(frame)] = call
            INSIDE.set(call)
            if now - self.told > BEAT:
                self.told = now
                send({"at": path, "fn": name, "ms": round(1000 * call["at"])})
        return self.follow(call, path)

    def follow(self, call: Data, path: str) -> TraceFunction:
        """Watch the lines of one call until it answers, fails or waits."""
        with alone():
            checks = self.checks(path)
        failed: list[BaseException] = []

        def local(frame: FrameType, event: str, value: Any) -> TraceFunction:
            if event == "line":
                call["ran"].append(frame.f_lineno)
                if frame.f_lineno in checks and str(frame.f_lineno) not in call["saw"]:
                    with alone():
                        self.saw(call, frame, checks[frame.f_lineno])
            elif event == "exception":
                failed[:] = [value[1]]
            else:  # it returns
                last = dis.opname[frame.f_code.co_code[frame.f_lasti]]
                if last not in WAITS:  # else it comes back later
                    with alone():
                        self.ended(call, frame, value, failed if last not in LEAVES else [])
            return local

        return local

    def saw(self, call: Data, frame: FrameType, wanted: list[tuple[str, list[str]]]) -> None:
        """Keep the values that an “if” looks at, right before it does."""
        seen: Data = {}
        for text, (name, *inner) in wanted:
            known = frame.f_locals if name in frame.f_locals else frame.f_globals
            with contextlib.suppress(Exception):  # it isn't set yet, or can't be asked
                value = known[name]
                for x in inner:
                    value = getattr(value, x)
                seen[text] = self.taken.plain(value, "", 3)
        self.order += 1
        call["saw"][str(frame.f_lineno)] = {"order": self.order, "values": seen}

    def ended(self, call: Data, frame: FrameType, value: Any, failed: list[BaseException]) -> None:
        """A call is over. Keep what it gave, or the error that it ended with."""
        if failed:
            says = self.taken.text(str(failed[0]))
            call["raised"] = {"$type": type(failed[0]).__name__, "says": says}
        else:
            call["result"] = self.taken.plain(value)
        call["now"] = self.taken.state(frame)
        call["took"] = time.perf_counter() - self.begun - call["at"]
        with self.lock:
            self.frames.pop(id(frame), None)
            open_ones = list(self.frames.values())
        INSIDE.set(next((c for c in open_ones if c["n"] == call["parent"]), None))

    def logged(self, line: str) -> None:
        """Keep a line of the log with the call that wrote it."""
        now = INSIDE.get()
        if self.on and now and line.strip():
            at = time.perf_counter() - self.begun
            now["log"].append({"at": at, "line": self.taken.text(line.rstrip())})

    def printed(self, text: str) -> None:
        """What the program prints comes in pieces. A line is whole when it ends."""
        *whole, self.piece = f"{self.piece}{text}".split("\n")
        for line in whole:
            self.logged(line)

    def rows(self) -> list[str]:
        """Every line in the program's own log files, and what it wrote to its error output."""
        texts = [Path(f).read_text(encoding="utf-8") for f in self.logs if Path(f).is_file()]
        return "".join(texts).splitlines() + [x.rstrip("\n") for x in self.aside]

    def settle(self) -> int:
        """Wait until the log of what came before this test is written, and count its lines."""
        was = -1
        while was != (now := len(self.rows())):
            was = now
            time.sleep(PAUSE if self.logs else 0)
        return now

    def written(self) -> None:
        """Give each line of the program's log to the call that handed it over.

        Lines are only read, never made: a call whose line isn't there gets none.
        """
        calls = [c for c in self.calls if c["fn"] == self.log.get("written_by")]
        until = time.monotonic() + SETTLE
        found: dict[int, str] = {}
        while calls and len(found) < len(calls) and time.monotonic() < until:
            rows, found = self.rows()[self.before :], {}
            for call in calls:
                given = list(call["args"].values())
                line: Data = given[0] if given else {}
                known = [f'"{v}"' for v in line.values() if isinstance(v, str) and v]
                known.remove(f'"{line["$type"]}"')
                at = next((i for i, r in enumerate(rows) if all(k in r for k in known)), None)
                if at is not None:
                    found[call["n"]] = rows.pop(at)
            time.sleep(PAUSE)  # the program writes its log in a thread of its own
        for call in (c for c in calls if c["n"] in found):
            call["log"].append(
                {"at": call["at"], "line": self.taken.text(found[call["n"]].strip())}
            )

    def left(self, event: str, args: tuple[Any, ...]) -> None:
        """A file is opened, or another program starts. What that does isn't seen here."""
        self.used.add(looks(event, args, self.start))
        if event == "open" and args and fnmatch(str(args[0]), self.log.get("files", "\0")):
            self.logs[str(args[0])] = None
        if (
            self.on
            and event in {"subprocess.Popen", "os.fork", "os.posix_spawn"}
            and (now := INSIDE.get())
        ):
            now["gaps"].append(Path(str(args[0])).name if args else "a copy of this program")

    # ---- pytest

    def pytest_runtest_setup(self) -> None:
        """Forget the test before, also when this one can't begin."""
        self.logs, self.aside = {}, []
        self.clear()

    def pytest_runtest_call(self, item: pytest.Item) -> None:
        """Begin to watch, right before the test itself starts."""
        self.clear()
        self.before = self.settle()
        send({"started": item.nodeid})
        self.out, write = sys.stdout, sys.stdout.write
        self.out.write = lambda text: (self.printed(text), write(text))[1]
        self.err, aside = sys.stderr, sys.stderr.write
        self.err.write = lambda text: (self.aside.append(text), aside(text))[1]
        self.on = True
        self.watched = sys.gettrace(), threading.gettrace()
        threading.settrace_all_threads(self.called)
        sys.settrace(self.called)

    def pytest_assertion_pass(self, lineno: int, orig: str, expl: str) -> None:
        """A check of the test held. Pytest tells what it saw."""
        seen = {
            "line": lineno,
            "says": orig,
            "saw": self.taken.text(expl),
            "calls": len(self.calls),
        }
        self.proved.append(seen)

    def stop(self) -> None:
        """Stop watching. Who watched before, such as a debugger, goes on."""
        if self.on:
            here, others = self.watched
            threading.settrace_all_threads(others)
            sys.settrace(here)
        self.on = False

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        """Stop watching, and send what was recorded."""
        self.stop()
        vars(self.out).pop("write", None)
        vars(self.err).pop("write", None)
        self.written()
        if report.when == "call" or report.outcome != "passed":
            said = [x for x in report.longreprtext.splitlines() if x.startswith("E  ")]
            skip = report.longrepr if isinstance(report.longrepr, tuple) else ("", 0, "")
            why = said[0].removeprefix("E").strip() if said else skip[2].removeprefix("Skipped: ")
            done: Data = {
                "test": report.nodeid,
                "result": report.outcome,
                "why": self.taken.text(why),
                "took": report.duration,
                "used": sorted(self.used - {""}),
                "calls": self.calls,
                "proved": self.proved,
            }
            send({"done": self.taken.hidden(done)})


class Lines(logging.Handler):
    """Passes the lines of the log on to the recorder."""

    def __init__(self, recorder: Recorder) -> None:
        super().__init__()
        self.recorder = recorder

    def emit(self, record: logging.LogRecord) -> None:
        """Take one line of the log."""
        self.recorder.logged(f"{record.levelname} {record.getMessage()}")


def main(words: list[str]) -> int:
    """Play these tests of a project, and send what happens."""
    root = Path(words[0]).resolve()
    recorder = Recorder(root)
    lines, path, cache = Lines(recorder), [*sys.path], sys.pycache_prefix
    sys.path.insert(0, str(root))
    logging.getLogger().addHandler(lines)
    sys.addaudithook(recorder.left)
    # Its own place for compiled files: pytest only tells of checks in files compiled for that.
    sys.pycache_prefix = compiled = tempfile.mkdtemp(prefix="tellback-")
    own = ["-q", "--capture=sys", "-p", "no:cacheprovider"]
    for more in ("enable_assertion_pass_hook=true", "verbosity_assertions=2"):
        own += ["-o", more]
    try:
        return int(pytest.main([*own, *words[1:]], plugins=[recorder]))
    finally:
        shutil.rmtree(compiled, ignore_errors=True)
        sys.path[:], sys.pycache_prefix = path, cache
        logging.getLogger().removeHandler(lines)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

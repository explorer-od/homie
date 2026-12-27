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
import dataclasses
import dis
import json
import logging
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import tomllib
from collections.abc import Iterator
from fnmatch import fnmatch
from pathlib import Path
from types import FrameType
from typing import Any

from tellback.child.sitecustomize import is_test, looks
from tellback.data import Data

SECRET = re.compile(
    r"(token|secret|password|passphrase|apikey|privatekey|masterkey|keyhex|credentials?|cookie|"
    r"authorization)$"
)
"""How the names of values end that nobody may see. Nothing of them is ever kept."""
LEAVES, WAITS = {"RETURN_VALUE", "RETURN_CONST"}, {"YIELD_VALUE", "RESUME"}
DEEPEST, LONGEST, BIG = 5, 600, 400
SETTLE, PAUSE = 1.0, 0.02  # seconds that a log may take to reach its file, and between looks
MASK, SHORT = "[redacted]", 4  # a value this short is a number or a word, not a key
MARK = "::tellback:: "
OWN = f"{Path(__file__).resolve().parent}/"
BEAT = 0.05
"""How often, in seconds, a running test says where it is."""
INSIDE: contextvars.ContextVar[Data | None] = contextvars.ContextVar("inside", default=None)
"""The call that is running here. Python copies it into every task that a call starts."""

BUSY = threading.local()
"""Marks a thread in which the recorder itself is at work. The other threads are still watched."""


@contextlib.contextmanager
def alone() -> Iterator[None]:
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
        self.asks: dict[str, dict[int, list[tuple[str, object]]]] = {}
        self.secrets: set[str] = set()
        self.used: set[str] = set()
        self.log = self.settings().get("logs", {})
        self.logs: dict[str, None] = {}
        self.aside: list[str] = []
        self.before, self.piece = 0, ""
        self.out, self.err = sys.stdout, sys.stderr
        for name, value in os.environ.items():
            self.learn(value, name, DEEPEST)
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

    # ---- values as plain data

    def text(self, value: str) -> str:
        """A text, cut short, with nothing left of any known secret in it."""
        for secret in sorted(self.secrets, key=len, reverse=True):
            if secret in value:
                value = value.replace(secret, MASK)
        return value if len(value) <= LONGEST else value[:LONGEST] + "…"

    def hidden(self, value: object) -> object:
        """The same again without secrets that only later turned out to be one."""
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, dict):
            return {k: self.hidden(v) for k, v in value.items()}
        return [self.hidden(v) for v in value] if isinstance(value, list) else value

    def learn(self, value: str, name: str, depth: int) -> None:
        """Remember what must not be shown, by the name it has here or inside a message."""
        if SECRET.search(re.sub("[^a-z0-9]", "", name.casefold())) and len(value) > SHORT:
            self.secrets |= {value, value.rsplit(maxsplit=1)[-1]}
        if value[:1] in "{[" and depth < DEEPEST:
            with contextlib.suppress(ValueError):
                self.plain(json.loads(value), name, depth + 1)

    def plain(self, value: object, name: str = "", depth: int = 0) -> object:  # noqa: PLR0911
        """A value as plain data, without the secrets in it."""
        if isinstance(value, str):
            self.learn(value, name, depth)
            return self.text(value)
        if value is None or isinstance(value, bool | int | float):
            return value
        kind = type(value).__name__
        if depth > DEEPEST:
            return {"$type": kind}
        if hasattr(value, "model_dump"):
            fields = value.model_dump()
        elif dataclasses.is_dataclass(value) and not isinstance(value, type):
            fields = {f.name: getattr(value, f.name) for f in dataclasses.fields(value)}
        elif isinstance(value, dict):
            return {str(k): self.plain(v, str(k), depth + 1) for k, v in list(value.items())[:20]}
        elif isinstance(value, list | tuple | set | frozenset):
            some = sorted(value, key=str) if isinstance(value, set | frozenset) else value
            return [self.plain(v, name, depth + 1) for v in list(some)[:20]]
        elif isinstance(value, BaseException):
            return {"$type": kind, "says": self.text(str(value))}
        else:
            return {"$type": kind}
        big = depth > 0 and len(json.dumps(fields, default=str)) > BIG
        shown = {k: v for k, v in fields.items() if not big or isinstance(v, str | int | bool)}
        return {"$type": kind} | {k: self.plain(v, k, depth + 1) for k, v in shown.items()}

    def state(self, frame: FrameType) -> dict[str, object]:
        """What an object keeps for later: how many things are in its own lists and tables."""
        me = frame.f_locals.get("self")
        own = getattr(me, "__dict__", {}) if me is not None else {}
        return {k: len(v) for k, v in own.items() if isinstance(v, list | dict | set)} | {
            k: v for k, v in own.items() if type(v) in (int, bool)
        }

    # ---- the checks of a file: the line of each "if", and the simple values it looks at

    def checks(self, path: str) -> dict[int, list[tuple[str, object]]]:
        """The line of each “if” in a file, with the simple values that it looks at."""
        if path not in self.asks:
            found: dict[int, list[tuple[str, object]]] = {}
            for node in ast.walk(ast.parse((self.root / path).read_text(encoding="utf-8"))):
                if isinstance(node, ast.If):
                    called = {id(x.func) for x in ast.walk(node.test) if isinstance(x, ast.Call)}
                    simple = [
                        x
                        for x in ast.walk(node.test)
                        if isinstance(x, ast.Attribute | ast.Name) and isinstance(x.ctx, ast.Load)
                    ]
                    inner = {id(x.value) for x in simple if isinstance(x, ast.Attribute)}
                    wanted = {ast.unparse(x): x for x in simple if id(x) not in called | inner}
                    found[node.lineno] = [
                        (t, compile(ast.Expression(x), "check", "eval")) for t, x in wanted.items()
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

    def called(self, frame: FrameType, event: str, _: object) -> object:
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
                n: self.plain(frame.f_locals[n], n)
                for n in names
                if n not in {"self", "cls"} and n in frame.f_locals
            }
            above, now = self.parent(frame), time.perf_counter()
            call = {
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
                "was": self.state(frame),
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

    def follow(self, call: Data, path: str) -> object:
        """Watch the lines of one call until it answers, fails or waits."""
        with alone():
            checks, failed = self.checks(path), [None]

        def local(frame: FrameType, event: str, value: object) -> object:
            if event == "line":
                call["ran"].append(frame.f_lineno)
                if frame.f_lineno in checks and str(frame.f_lineno) not in call["saw"]:
                    seen: Data = {}
                    with alone():
                        for text, simple in checks[frame.f_lineno]:
                            try:
                                seen[text] = self.plain(
                                    eval(simple, frame.f_globals, frame.f_locals),  # noqa: S307
                                    "",
                                    3,
                                )
                            except Exception:  # noqa: BLE001, S112 - a name that isn't set yet
                                continue
                        self.order += 1
                        call["saw"][str(frame.f_lineno)] = {"order": self.order, "values": seen}
            elif event == "exception":
                failed[0] = value
            elif event == "return":
                last = dis.opname[frame.f_code.co_code[frame.f_lasti]]
                broke = failed[0] is not None and last not in LEAVES | WAITS
                if last in WAITS:  # it waits, and comes back later
                    return local
                with alone():
                    if broke:
                        call["raised"] = {
                            "$type": failed[0][0].__name__,
                            "says": self.text(str(failed[0][1])),
                        }
                    else:
                        call["result"] = self.plain(value)
                    call["now"], call["took"] = (
                        self.state(frame),
                        time.perf_counter() - self.begun - call["at"],
                    )
                    with self.lock:
                        self.frames.pop(id(frame), None)
                        open_ones = list(self.frames.values())
                    INSIDE.set(next((c for c in open_ones if c["n"] == call["parent"]), None))
            return local

        return local

    def logged(self, line: str) -> None:
        """Keep a line of the log with the call that wrote it."""
        now = INSIDE.get()
        if self.on and now and line.strip():
            at = time.perf_counter() - self.begun
            now["log"].append({"at": at, "line": self.text(line.rstrip())})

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
                line = next(iter(call["args"].values()), {})
                known = [f'"{v}"' for v in line.values() if isinstance(v, str) and v]
                known.remove(f'"{line["$type"]}"')
                at = next((i for i, r in enumerate(rows) if all(k in r for k in known)), None)
                if at is not None:
                    found[call["n"]] = rows.pop(at)
            time.sleep(PAUSE)  # the program writes its log in a thread of its own
        for call in (c for c in calls if c["n"] in found):
            call["log"].append({"at": call["at"], "line": self.text(found[call["n"]].strip())})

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
        """Forget the log files of the test before."""
        self.logs, self.aside = {}, []

    def pytest_runtest_call(self, item: object) -> None:
        """Begin to watch, right before the test itself starts."""
        self.clear()
        self.before = self.settle()
        send({"started": item.nodeid})
        self.out, write = sys.stdout, sys.stdout.write
        self.out.write = lambda text: (self.printed(text), write(text))[1]
        self.err, aside = sys.stderr, sys.stderr.write
        self.err.write = lambda text: (self.aside.append(text), aside(text))[1]
        self.on = True
        threading.settrace_all_threads(self.called)
        sys.settrace(self.called)

    def pytest_assertion_pass(self, lineno: int, orig: str, expl: str) -> None:
        """A check of the test held. Pytest tells what it saw."""
        seen = {"line": lineno, "says": orig, "saw": self.text(expl), "calls": len(self.calls)}
        self.proved.append(seen)

    def pytest_runtest_logreport(self, report: object) -> None:
        """Stop watching, and send what was recorded."""
        sys.settrace(None)
        threading.settrace_all_threads(None)
        self.on = False
        vars(self.out).pop("write", None)
        vars(self.err).pop("write", None)
        self.written()
        if report.when == "call" or report.outcome != "passed":
            said = [x for x in report.longreprtext.splitlines() if x.startswith("E  ")]
            why = self.text(said[0].removeprefix("E").strip()) if said else ""
            done = {
                "test": report.nodeid,
                "result": report.outcome,
                "why": why,
                "took": report.duration,
                "used": sorted(self.used - {""}),
                "calls": self.calls,
                "proved": self.proved,
            }
            send({"done": self.hidden(done)})


class Lines(logging.Handler):
    """Passes the lines of the log on to the recorder."""

    def __init__(self, recorder: Recorder) -> None:
        super().__init__()
        self.recorder = recorder

    def emit(self, record: logging.LogRecord) -> None:
        """Take one line of the log."""
        self.recorder.logged(f"{record.levelname} {record.getMessage()}")


if __name__ == "__main__":
    import pytest

    root = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(root))
    recorder = Recorder(root)
    logging.getLogger().addHandler(Lines(recorder))
    sys.addaudithook(recorder.left)
    # Its own place for compiled files: pytest only tells of checks in files compiled for that.
    sys.pycache_prefix = tempfile.mkdtemp(prefix="tellback-")
    own = [
        "-q",
        "--capture=sys",
        "-p",
        "no:cacheprovider",
        "-o",
        "enable_assertion_pass_hook=true",
        "-o",
        "verbosity_assertions=2",
    ]
    code = pytest.main([*own, *sys.argv[2:]], plugins=[recorder])
    shutil.rmtree(sys.pycache_prefix, ignore_errors=True)
    sys.exit(int(code))

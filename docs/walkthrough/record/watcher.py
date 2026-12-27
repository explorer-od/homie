"""Watches homie's own code while it runs: every call, what went in, what came out and which lines ran.

Nothing in homie is changed. Python itself reports each call. A key is cut to its first four letters before
anything is kept.
"""

import dataclasses
import dis
import sys
from collections.abc import Callable
from pathlib import Path
from types import FrameType

RETURNS = {"RETURN_VALUE", "RETURN_CONST", "YIELD_VALUE"}
SECRETS = {"token", "master_key"}
UNNAMED = {"<genexpr>", "<lambda>", "<listcomp>", "<dictcomp>", "<setcomp>", "<module>"}
OPAQUE = {"JobParts", "Settings", "JobConfig"}
WATCHED = ("harness/", "items/")
DEEPEST = 6


def cut(key: str) -> str:
    """The first four letters of a key."""
    return key[:4] + "…"


class Watcher:
    """Keeps every call into the watched folders of one repository."""

    def __init__(self, root: Path) -> None:
        """Watch the code under this folder."""
        self.root = f"{root.resolve()}/"
        self.calls: list[dict[str, object]] = []
        self._open: list[dict[str, object]] = []
        self._on = False

    def record(self, work: Callable[[], object]) -> object:
        """Do the work and keep the calls it makes."""
        self.calls, self._open, self._on = [], [], True
        before = sys.gettrace()
        sys.settrace(self._called)
        try:
            return work()
        finally:
            sys.settrace(before)
            self._on = False

    def plain(self, value: object, key: str = "", depth: int = 0) -> object:
        """A value as plain data, with keys cut and large objects named instead of copied."""
        if key in SECRETS and isinstance(value, str) and value:
            return cut(value)
        if value is None or isinstance(value, bool | int | float | str):
            return value
        kind = type(value).__name__
        if hasattr(value, "model_dump"):
            return self._message(value, kind)
        if dataclasses.is_dataclass(value) and not isinstance(value, type):
            if kind in OPAQUE:
                return {"$object": kind}
            fields = [field.name for field in dataclasses.fields(value)]
            return {"$type": kind} | {
                f: self.plain(getattr(value, f), f, depth + 1) for f in fields
            }
        if isinstance(value, dict) and depth < DEEPEST:
            return {str(k): self.plain(x, str(k), depth + 1) for k, x in value.items()}
        if isinstance(value, list | tuple) and depth < DEEPEST:
            return [self.plain(x, key, depth + 1) for x in value]
        if isinstance(value, set | frozenset):
            return sorted(str(x) for x in value)
        if callable(value):
            return {"$function": getattr(value, "__qualname__", kind).split(".<locals>")[0]}
        return {"$object": kind}

    @staticmethod
    def _message(value: object, kind: str) -> dict[str, object]:
        if kind == "Item":
            return {"$item": f"{value.id}@{value.version}"}
        if kind == "ItemAbilitiesItem":
            return {"$ability": value.id, "action": value.action}
        if kind == "ItemAbilitiesItemPhrasesItem":
            return {"$phrase": value.pattern, "language": value.language}
        return {"$type": kind, **value.model_dump()}

    def _skipped(self, frame: FrameType) -> bool:
        code = frame.f_code
        if not self._on or not code.co_filename.startswith(self.root):
            return True
        path = code.co_filename.removeprefix(self.root)
        hidden = code.co_name in UNNAMED or code.co_name.startswith("__")
        return hidden or not path.startswith(WATCHED) or "SchemaValidator" in code.co_qualname

    def _called(self, frame: FrameType, event: str, _: object) -> Callable | None:
        if event != "call" or self._skipped(frame):
            return None
        code, self._on = frame.f_code, False
        names = code.co_varnames[: code.co_argcount + code.co_kwonlyargcount]
        seen = [n for n in names if n not in {"self", "cls"} and n in frame.f_locals]
        call: dict[str, object] = {
            "n": len(self.calls),
            "parent": self._open[-1]["n"] if self._open else None,
            "fn": code.co_qualname,
            "at": f"{code.co_filename.removeprefix(self.root)}:{code.co_firstlineno}",
            "args": {n: self.plain(frame.f_locals[n], n) for n in seen},
            "ran": [],
        }
        self.calls.append(call)
        self._open.append(call)
        self._on = True
        return self._inside(call)

    def _inside(self, call: dict[str, object]) -> Callable:
        failed: list[tuple | None] = [None]
        ran: list[int] = call["ran"]

        def local(frame: FrameType, event: str, value: object) -> Callable:
            if event == "line":
                if not ran or ran[-1] != frame.f_lineno:
                    ran.append(frame.f_lineno)
            elif event == "exception":
                failed[0] = value
            elif event == "return":
                self._on = False
                # Left by an error or by a return: the last instruction tells them apart.
                last = dis.opname[frame.f_code.co_code[frame.f_lasti]]
                if failed[0] is not None and last not in RETURNS:
                    call["raised"] = {"type": failed[0][0].__name__, "message": str(failed[0][1])}
                else:
                    call["result"] = self._result(str(call["fn"]), value)
                if self._open and self._open[-1] is call:
                    self._open.pop()
                self._on = True
            return local

        return local

    def _result(self, name: str, value: object) -> object:
        if name.endswith("_pair_cb"):
            value = (value[0], cut(value[1]))
        return self.plain(value, "token" if "token" in name else "")

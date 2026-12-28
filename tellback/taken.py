"""Turns what a running program holds into plain values, with no secret left in them."""

import contextlib
import dataclasses
import json
import os
import re
from collections.abc import Callable, Iterable, Sized
from types import FrameType
from typing import cast

from tellback.data import Data, is_list, is_table

SECRET = re.compile(
    r"(token|secret|password|passphrase|apikey|privatekey|masterkey|keyhex|credentials?|cookie|"
    r"authorization)$"
)
"""How the names of values end that nobody may see. Nothing of them is ever kept."""
DEEPEST, LONGEST, BIG = 5, 600, 400
MASK, SHORT = "[redacted]", 4  # a value this short is a number or a word, not a key


class Taken:
    """Copies values, and remembers every secret that it meets."""

    def __init__(self) -> None:
        self.secrets: set[str] = set()
        for name, value in os.environ.items():
            self.learn(value, name, DEEPEST)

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
        if is_table(value):
            return {k: self.hidden(v) for k, v in value.items()}
        return [self.hidden(v) for v in value] if is_list(value) else value

    def learn(self, value: str, name: str, depth: int) -> None:
        """Remember what must not be shown, by the name it has here or inside a message."""
        if SECRET.search(re.sub("[^a-z0-9]", "", name.casefold())) and len(value) > SHORT:
            self.secrets |= {value, value.rsplit(maxsplit=1)[-1]}
        if value[:1] in "{[" and depth < DEEPEST:
            with contextlib.suppress(ValueError):
                self.plain(json.loads(value), name, depth + 1)

    def plain(self, value: object, name: str = "", depth: int = 0) -> object:
        """A value as plain data, without the secrets in it."""
        if isinstance(value, str):
            self.learn(value, name, depth)
            return self.text(value)
        if value is None or isinstance(value, bool | int | float):
            return value
        if depth <= DEEPEST and is_table(value):
            return {str(k): self.plain(v, str(k), depth + 1) for k, v in list(value.items())[:20]}
        if depth <= DEEPEST and isinstance(value, list | tuple | set | frozenset):
            many = cast("Iterable[object]", value)
            some = sorted(many, key=str) if isinstance(value, set | frozenset) else many
            return [self.plain(v, name, depth + 1) for v in list(some)[:20]]
        kind = {"$type": type(value).__name__}
        return {**kind, **self.fields(value, depth)} if depth <= DEEPEST else kind

    def fields(self, value: object, depth: int) -> Data:
        """What an object holds, by the names that its class gives it."""
        if isinstance(value, BaseException):
            return {"says": self.text(str(value))}
        dump: Callable[[], Data] | None = getattr(value, "model_dump", None)
        fields: Data = {}
        if dump:
            fields = dump()
        elif dataclasses.is_dataclass(value) and not isinstance(value, type):
            fields = {f.name: getattr(value, f.name) for f in dataclasses.fields(value)}
        big = depth > 0 and len(json.dumps(fields, default=str)) > BIG
        shown = {k: v for k, v in fields.items() if not big or isinstance(v, str | int | bool)}
        return {k: self.plain(v, k, depth + 1) for k, v in shown.items()}

    @staticmethod
    def state(frame: FrameType) -> Data:
        """What an object keeps for later: how many things are in its own lists and tables."""
        own: Data = getattr(frame.f_locals.get("self"), "__dict__", {})
        many = {
            k: len(cast("Sized", v)) for k, v in own.items() if isinstance(v, list | dict | set)
        }
        return many | {k: v for k, v in own.items() if type(v) in (int, bool)}

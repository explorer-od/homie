"""Checks that a page shows no value that its own run never saw.

It doesn't use the parts of Tellback that made the page. It takes the finished page and the
recordings, and looks for each value of the page in the recording of its own test.
"""

import contextlib
import json
import os
import re
from collections.abc import Iterator
from typing import Any

from tellback.data import Data, is_list, is_table
from tellback.pack import unpack

CUT = "…"
DATA = re.compile(r'<script type="application/json" id="data">(.*?)</script>', re.DOTALL)
KEY = re.compile(
    r"token|secret|passw|api_?key|private_?key|credential|authorization", re.IGNORECASE
)
LONG = re.compile(r"\S{12,}")
OWN = {"yes", "no", "nothing", "", "Nothing was sent in this run"}
"""What Tellback itself says for true, false, and nothing."""


def leaves(value: object, name: str = "") -> Iterator[tuple[str, object]]:
    """Every single value inside a value, and every name of one, with the name it has there."""
    if isinstance(value, str) and value[:1] in "{[":
        with contextlib.suppress(ValueError):
            value = json.loads(value)
    if is_table(value):
        for k, v in value.items():
            yield "", k
            yield from leaves(v, k)
    elif is_list(value):
        for v in value:
            yield from leaves(v, name)
    else:
        yield name, value


class Seen:
    """Everything that was seen in one run, and the project's own words around values."""

    def __init__(self, run: Data, types: Data) -> None:
        kept = ("args", "result", "raised", "saw", "was", "now", "log")
        found = list(leaves([[c.get(k) for k in kept] for c in run["calls"]]))
        found += leaves(run["proved"])
        self.values = {str(v) for _, v in found}
        self.values |= {x["line"] for c in run["calls"] for x in c["log"]}
        self.values |= {self.plain(v) for n, v in found if n == "$type"}
        self.whole = "\n".join(sorted(self.values))
        says = [
            s for x in types.get("says", {}).values() for s in ([x] if isinstance(x, str) else x)
        ]
        glue = {p.strip(" “”,") for s in says for p in re.split(r"\{\w+\}", s)}
        self.glue = sorted(filter(None, glue), key=len, reverse=True)

    @staticmethod
    def plain(name: object) -> str:
        """The name of a type in plain words."""
        return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(name)).lower()

    def value(self, value: object) -> bool:
        """Whether this value was seen, whole, or cut short where the page says so."""
        if value is None or isinstance(value, bool) or str(value) in self.values | OWN:
            return True
        return CUT in str(value) and all(p in self.whole for p in str(value).split(CUT))

    def sentence(self, text: str) -> bool:
        """Whether a sentence holds only values that were seen, and the project's own words."""
        if self.value(text):
            return True
        for word in self.glue:
            text = text.replace(word, " ")
        parts = [p.rstrip(CUT) for p in re.split(r"[\s“”,:]+", text)]
        return all(p in self.whole for p in parts)


def body(text: str) -> Data:
    """What a finished page holds."""
    found = DATA.search(text)
    return unpack(json.loads(found[1])) if found else {}


def shown(route: Data) -> Iterator[tuple[str, object, bool]]:
    """Every value that a route shows: where, what, and whether it is a sentence."""
    for step in route["steps"]:
        for call in [step, *step["inner"], *step["asked"]]:
            for part in ("got", "gave", "raised"):
                yield from (
                    (f"step {step['no']}, {part}", v, False) for _, v in leaves(call.get(part))
                )
            yield f"step {step['no']}, carried", call["carried"], True
            yield f"step {step['no']}, returned", call["returned"], True
            for side in ("in", "out"):
                yield from (
                    (f"step {step['no']}, {side}", v, True) for _, v in call[side]["fields"]
                )
    yield from (("log", x["what"], True) for x in route["log"])
    yield from (("check", c["actual"], True) for c in route["proof"]["checks"])
    yield from (("answer", route[k], True) for k in ("who", "starts", "ends"))


def made_up(told: Data, runs: dict[str, Data], types: Data) -> list[str]:
    """Each value of a page that its own run never saw."""
    out: list[Any] = []
    for route in (r for s in told["scenarios"] for r in s["routes"]):
        run = runs.get(route["test"])
        if not run:
            out.append(f"{route['test']}: the page shows it, but no run of it is known")
        elif route["steps"]:
            seen = Seen(run, types)
            out += [f"{route['test']}: {where} shows “{value}”, and its run never saw that"
                    for where, value, said in shown(route)
                    if not (seen.sentence(str(value)) if said else seen.value(value))]  # fmt: skip
    return list(dict.fromkeys(out))


def leaks(told: Data) -> list[str]:
    """What looks like a key on the page. A copy that holds one isn't saved."""
    told = {k: v for k, v in told.items() if k not in {"contracts", "types", "code", "health"}}
    text = json.dumps(told, ensure_ascii=False)
    named = {n for n, v in leaves(told) if isinstance(v, str) and KEY.search(n) and LONG.search(v)}
    known = {n for n, v in os.environ.items() if KEY.search(n) and LONG.fullmatch(v) and v in text}
    return [f"The page holds what looks like a key: {name}" for name in sorted(named | known)]

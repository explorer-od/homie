"""Finds and says values: what a message holds, in one line that a person can read."""

import json
import re

from tellback.data import Data, held, leaves

LINE, CARD = 60, 3
LABEL = re.compile(r"^(Scenario|Order|Title|Kind): *(.+)$", re.MULTILINE)


def first(text: str | None) -> str:
    """The first sentence, without the rule names a programmer adds."""
    line = re.sub(r"\s+", " ", (text or "").strip().split("\n\n")[0])
    line = re.sub(r" \((?:[A-Z]+-\d+(?:\.\.\d+)?(?:, | and )?)+\)", "", line)
    return re.split(r"(?<=[.!?])\s+(?=[A-Z“\"])", line)[0]


def labels(doc: str | None) -> dict[str, str]:
    """The labels a person wrote in the text of a test or a test file."""
    found = {k.lower(): v.strip() for k, v in LABEL.findall(doc or "")}
    return {"title": first(doc).rstrip("."), **found}


def find(value: object, name: str) -> object:
    """The first thing with this name, anywhere inside a value."""
    todo = [value]
    while todo:
        one = todo.pop(0)
        if isinstance(one, str) and one.startswith("{"):
            one = opened(one)
        if isinstance(one, dict):
            if name in one:
                return one[name]
            todo += one.values()
        elif isinstance(one, list):
            todo += one
    return None


def opened(value: object) -> object:
    """A text that holds JSON, as the message it is."""
    if isinstance(value, str) and value[:1] in "{[":
        try:
            return json.loads(value)
        except ValueError:
            return value
    if isinstance(value, dict):
        return {k: opened(v) for k, v in value.items()}
    return [opened(v) for v in value] if isinstance(value, list) else value


def say(value: object) -> str:
    """A plain value in words."""
    if isinstance(value, list) and all(isinstance(x, str) for x in value):
        return ", ".join(value)
    return "" if value is None else str(value)


class Words:
    """Says values the way .tellback/types.toml tells it to."""

    def __init__(self, types: Data, contracts: dict[str, Data]) -> None:
        self.says = types.get("says", {})
        self.contracts = contracts

    def short(self, value: object) -> str:
        """A value in one line, the way .tellback/types.toml says it."""
        value = opened(value)
        if isinstance(value, dict):
            kind = value.get("$type") or next(
                (k for k, c in self.contracts.items() if c["format"] == value.get("format")), ""
            )
            if kind in self.says:
                return self.best(self.says[kind], value)
            return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", kind).lower()
        if isinstance(value, list):
            return next((x for x in map(self.short, reversed(value)) if x), "nothing")
        if isinstance(value, bool) or value is None:
            return {True: "yes", False: "no", None: ""}[value]
        return str(value) if len(str(value)) <= LINE else str(value)[: LINE - 3] + "…"

    def best(self, patterns: str | list[str], value: object) -> str:
        """The first of these sentences whose names all have a value here."""
        for one in [patterns] if isinstance(patterns, str) else patterns:
            if all(find(value, n) not in (None, "", []) for n in re.findall(r"\{(\w+)\}", one)):
                return self.said(one, value)
        return ""

    @staticmethod
    def said(pattern: str, value: object) -> str:
        """A sentence of the project with its names in braces filled in."""
        return re.sub(r"\{(\w+)\}", lambda m: say(find(value, m[1])), pattern).strip()

    def main(self, call: Data) -> object:
        """What a call is about: its last value of a known kind, or else all that it got."""
        given = [opened(v) for v in call["args"].values()]
        known = [
            v
            for v in given
            if isinstance(v, dict) and (self.contract(v) or v.get("$type") in self.says)
        ]
        return known[-1] if known else call["args"]

    def told(self, value: object) -> str:
        """The project's own message inside a value, in one line, or else its plain values."""
        found = self.inside(value)
        if said := self.short(found):
            return said
        plain = opened(found)
        rows = plain.items() if isinstance(plain, dict) else ()
        return ", ".join(f"{k} {self.short(v)}" for k, v in rows if k != "$type")

    def inside(self, value: object) -> object:
        """The project's own message inside a value, or the value itself."""
        todo = [opened(value)]
        while todo:
            one = todo.pop(0)
            if isinstance(one, dict) and self.contract(one):
                return one
            todo += one.values() if isinstance(one, dict) else one if isinstance(one, list) else []
        return value

    def brief(self, call: Data) -> str:
        """What is carried in, in one line: as [says] has it for the function, or for its value."""
        name = call["fn"].split(".")[-1]
        if name in self.says:
            return self.best(self.says[name], call["args"])
        main = self.main(call)
        return self.short(main) if main is not call["args"] else ""

    def contract(self, value: object) -> Data | None:
        """The message format of a value, if it has one. Another class may have the same name."""
        if not isinstance(value, dict) or set(value) <= {"$type"}:
            return None
        same = (c for c in self.contracts.values() if c["format"] == value.get("format"))
        return next(same, self.contracts.get(str(value.get("$type"))))

    def messages(self, sent: list[Data]) -> list[object]:
        """What went in with a format of its own, or everything if nothing has one."""
        return [v for x in sent for v in x.values() if self.contract(v)] or list(sent)

    def parcel(self, main: object, name: str = "") -> Data:
        """What is carried, as a card: its kind, its format if it has one, and its main fields."""
        main = opened(main)
        if isinstance(main, list):
            known = [v for x in main for v in (x if isinstance(x, list) else [x])]
            known = [v for v in known if isinstance(v, dict)]
            main = known[-1] if known else main
        if not isinstance(main, dict):
            return {"type": "", "contract": "", "held": [], "fields": []}
        contract, kind = self.contract(main), str(main.get("$type", ""))
        named = re.findall(
            r"\{(\w+)\}",
            str(self.says.get(name) or self.says.get(contract["type"] if contract else kind, "")),
        )
        names = [*named, *(n for n, _ in leaves(main) if n != "format")]
        fields = [[n, find(main, n)] for n in dict.fromkeys(names)]
        fields = [[n, self.short(v)] for n, v in fields if v not in (None, "", [])]
        return {
            "type": kind or (contract["type"] if contract else ""),
            "contract": contract["format"] if contract else "",
            "held": held(contract, main) if contract else [],
            "fields": fields[:CARD],
        }

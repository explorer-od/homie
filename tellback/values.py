"""Finds and says values: what a message holds, in one line that a person can read."""

import json
import re

LINE = 60
LABEL = re.compile(r"^(Scenario|Who|Where|Wish|Starts|Kind|Ends): *(.+)$", re.MULTILINE)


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


class Words:
    """Says values the way .tellback/types.toml tells it to."""

    def __init__(self, types: dict, contracts: dict[str, dict]) -> None:
        self.says = types.get("says", {})
        self.stand_ins = types.get("stand_ins", {}).get("starts") or "\0"
        self.contracts = contracts

    def short(self, value: object) -> str:
        """A value in one line, the way .tellback/types.toml says it."""
        value = opened(value)
        if isinstance(value, dict):
            kind = value.get("$type") or next(
                (k for k, c in self.contracts.items() if c["format"] == value.get("format")), ""
            )
            if kind in self.says:
                return self.said(self.says[kind], value)
            return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", kind).lower()
        if isinstance(value, list):
            return next((x for x in map(self.short, reversed(value)) if x), "nothing")
        if isinstance(value, bool) or value is None:
            return {True: "yes", False: "no", None: ""}[value]
        return str(value) if len(str(value)) <= LINE else str(value)[: LINE - 3] + "…"

    def stand_in(self, name: str) -> bool:
        """Whether this is something that a test put in the place of the real thing."""
        return name.startswith(self.stand_ins)

    @staticmethod
    def said(pattern: str, value: object) -> str:
        """A sentence of the project with its names in braces filled in."""
        return re.sub(r"\{(\w+)\}", lambda m: str(find(value, m[1]) or ""), pattern).strip()

    def brief(self, call: dict) -> str:
        """What is carried in: as [says] has it for the function, or its last value that has one."""
        name = call["fn"].split(".")[-1]
        if name in self.says:
            return self.said(self.says[name], call["args"])
        known = [
            self.short(v)
            for v in call["args"].values()
            if isinstance(v, dict) and v.get("$type") in self.says
        ]
        return known[-1] if known else ""

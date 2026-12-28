"""Reads the six fields of a change, and checks what a program can check about them.

A change is one short file. It opens with what a person asked for, as a quote, and then answers six
questions. Each line ends with where it comes from.
"""

import re
from pathlib import Path
from typing import Any

from tellback.data import Data
from tellback.reader import Reader, plain

FIELDS = {
    "Want": "What happened before, and what happens now?",
    "Examples": "One that works, one that is refused, one that breaks",
    "Failure": "What does a person see when something it needs is missing, slow or wrong?",
    "Touches": "Which parts, data, permissions, message formats, limits and outside services?",
    "Must not change": "What has to stay as it is?",
    "Proof": "Which test shows each line above?",
}
KINDS = ("works", "refused", "breaks")
CELLS = ("kind", "given", "when", "then")
SOURCE = re.compile(r"\s*`(you: [\"“].+[\"”]|rule: [\w-]+|code: \S+|assumed)`\.?\s*$")
TEST = re.compile(r"`((?:[\w./-]+::)?test_\w+)`")
HOW = 'End it with `you: "…"`, `rule: ID`, `code: path` or `assumed`'


def words(text: str) -> str:
    """A text as plain words, to look one up in another."""
    return re.sub(r"\W+", " ", text.casefold()).strip()


def line(text: str, number: int) -> Data:
    """One line of a field: what it says, where that comes from, and the tests that it names."""
    found = SOURCE.search(text)
    source = found[1] if found else ""
    says = text[: found.start()] if found else text
    kind, _, value = source.partition(": ")
    return {"says": re.sub(TEST, "", says).strip(" |"), "source": kind, "from": value.strip('"“”'),
            "tests": TEST.findall(says), "line": number}  # fmt: skip


def read(text: str) -> Data:
    """A change file as data: its title, the request, and the lines of each field."""
    out: Data = {"title": "", "request": "", "fields": {}, "examples": []}
    at = ""
    for number, row in enumerate(text.splitlines(), 1):
        if row.startswith("# "):
            out["title"] = row[2:].strip()
        elif row.startswith("## "):
            at = row[3:].strip()
            out["fields"].setdefault(at, [])
        elif row.startswith(">") and not at:
            out["request"] = f"{out['request']} {row[1:].strip()}".strip()
        elif at == "Examples" and row.startswith("|"):
            cells = [c.strip() for c in row.strip("|").split("|")]
            if cells[0].casefold() in KINDS and len(cells) > len(CELLS):
                one = line(" ".join(cells[len(CELLS) :]), number)
                told = dict(zip(CELLS, cells, strict=False))
                out["examples"].append({**one, **told, "kind": cells[0].casefold()})
        elif at and (row.startswith("- ") or (row and not row.startswith(("|", "#")))):
            out["fields"][at].append(line(row.removeprefix("- "), number))
    return out


class Fields:
    """Holds one change file against the request, the rules, the code and the tests."""

    def __init__(self, reader: Reader, rules: set[str], tests: list[Data]) -> None:
        self.reader, self.rules = reader, rules
        self.tests = {t["id"].split("::")[1]: t["id"] for t in tests} | {
            t["id"]: t["id"] for t in tests
        }

    def wrong(self, path: str, told: Data) -> list[str]:
        """Everything that doesn't hold, each with how to repair it."""
        out: list[Any] = []
        if not told["title"]:
            out.append(f"{path}: it has no title. Begin with “# What changes”")
        if not told["request"]:
            out.append(f"{path}: the request is missing. Quote it under the title, after “> ”")
        for name, question in FIELDS.items():
            if not told["fields"].get(name) and not (name == "Examples" and told["examples"]):
                hint = f"{question.rstrip('?')}? “Nothing” is an answer, with its source"
                out.append(f"{path}: “{name}” is empty. {hint}")
        lines = [x for rows in told["fields"].values() for x in rows] + told["examples"]
        for one in lines:
            out += [f"{path}:{one['line']}: {w}" for w in self.source(one, told["request"])]
        nothing = any(x["says"].startswith("Nothing") for x in told["fields"].get("Examples", []))
        kinds = {x["kind"] for x in told["examples"]}
        out += [f"{path}: no example “{k}”. Add one, or say “Nothing” and why"
                for k in KINDS if k not in kinds and not nothing]  # fmt: skip
        out += [f"{path}:{x['line']}: this example names no test. Add the one that shows it"
                for x in told["examples"] if not x["tests"]]  # fmt: skip
        return out

    def source(self, one: Data, request: str) -> list[str]:
        """What is wrong with where one line comes from."""
        value = one["from"]
        out = [
            f"there is no test “{t}”. Write it, or correct the name"
            for t in one["tests"]
            if t not in self.tests
        ]
        if not one["source"]:
            if not one["tests"] or one["says"]:
                out.append(f"it doesn't say where this comes from. {HOW}")
        elif one["source"] == "you" and words(value) not in words(request):
            out.append(
                f"“{value}” isn't in the request. Quote the person's own words, or write `assumed`"
            )
        elif one["source"] == "rule" and plain(value) not in {plain(r) for r in self.rules}:
            out.append(f"there is no rule {value}")
        elif (
            one["source"] == "code" and not (Path(self.reader.root) / value.split("#")[0]).exists()
        ):
            out.append(f"there is no file {value}")
        return out

    def ids(self, tests: list[str]) -> list[str]:
        """The full names of tests."""
        return [self.tests[t] for t in tests if t in self.tests]

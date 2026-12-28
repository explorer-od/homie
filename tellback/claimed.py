"""Asks each rule of a part for six kinds of trouble, and says which tests claim to make it.

A claim is what a test's author wrote on it. It is never proof.
"""

import json
import os
import shlex
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path

from tellback.data import Data
from tellback.parts import Parts
from tellback.programs import start
from tellback.record import MARK

HERE = Path(__file__).parent
STARTED = ".tellback/started.toml"
KINDS: Data = tomllib.loads((HERE / "kinds.toml").read_text(encoding="utf-8"))


def some(number: int, what: str) -> str:
    """A number of things, in words."""
    return f"{number} {what}{'' if number == 1 else 's'}"


class Claimed:
    """The questions of the parts that were started, and the tests that claim to answer them."""

    def __init__(self, parts: Parts, tags: list[Data]) -> None:
        self.stations = {k: s for k, s in parts.stations.items() if s["rules"] and s["files"]}
        self.rules = {r["id"] for r in parts.reader.rules()}
        self.started: list[str] = parts.table(STARTED).get("parts", [])
        # A test with many cases was tagged once.
        named = [{**t, "test": t["test"].split("[")[0]} for t in tags]
        self.tags = [t for i, t in enumerate(named) if t not in named[:i]]

    def wrong(self) -> Iterator[str]:
        """What can't be right, whatever the tests do."""
        for part in self.started:
            if part not in self.stations:
                yield f"{STARTED}: there is no part “{part}” with rules and code"
        for tag in self.tags:
            if why := self.fault(tag):
                yield f"{tag['test']}: its tag “{tag['tag']}” is wrong, {why}"

    def fault(self, tag: Data) -> str:
        """Why a tag fits nothing."""
        if not tag["rule"]:
            return 'it has to name a rule, as in proves("ABC-1", kind="again")'
        if tag["rule"] not in self.rules:
            return f"no SPEC.md has a rule {tag['rule']}"
        if tag["tag"] == "proves" and not tag["kind"]:
            return f'it has to say the kind too, as in proves("{tag["rule"]}", kind="again")'
        if tag["tag"] == "proves" and tag["kind"] not in KINDS:
            return f"there is no kind “{tag['kind']}”. The kinds are {', '.join(KINDS)}"
        return ""

    def tests(self, rule: str, kind: str) -> list[str]:
        """The tests that claim to make this kind of trouble for this rule."""
        asked = ("proves", rule, kind)
        return [t["test"] for t in self.tags if (t["tag"], t["rule"], t["kind"]) == asked]

    def told(self) -> Iterator[str]:
        """Each part that was started, question by question, and how much was not started."""
        for part in (p for p in self.started if p in self.stations):
            rules = [r["id"] for r in self.stations[part]["rules"]]
            found = {(r, k): self.tests(r, k) for r in rules for k in KINDS}
            claimed = sum(map(bool, found.values()))
            asked = some(len(found), "question")
            yield f"{part}: {claimed} of {asked} claimed, {len(found) - claimed} not tested"
            for (rule, kind), tests in found.items():
                if tests:
                    yield f"  {rule}, {kind}: claimed by {', '.join(tests)}"
            for rule in rules:
                if unasked := [k for k in KINDS if not found[rule, k]]:
                    yield f"  {rule}: not tested for {', '.join(unasked)}"
        rest = [s for name, s in self.stations.items() if name not in self.started]
        if rest:
            many = some(sum(len(s["rules"]) for s in rest), "rule")
            yield f"Not started: {some(len(rest), 'part')} with {many}"


def claims(root: Path) -> tuple[list[str], list[str]]:
    """What is claimed in this project, and what is wrong with it."""
    parts, tags = Parts(root), list[Data]()
    for name, language in parts.table(".tellback/languages.toml").items():
        if "tags" not in language:
            return [], [f".tellback/languages.toml: [{name}] has no command “tags” to read them"]
        words = shlex.split(language["tags"])
        words[0] = sys.executable if words[0] == "python" else words[0]
        words = [x for w in words for x in (language["suite"] if w == "{tests}" else [w])]
        here = os.pathsep.join(filter(None, [str(HERE.parent), os.getenv("PYTHONPATH")]))
        done = start(words, root, {**os.environ, "PYTHONPATH": here})
        lines = done.communicate()[0].splitlines()
        if done.returncode:
            said = [x.lstrip("E ") for x in lines if x.startswith("E  ")] or lines[-1:]
            return [], [f"The tags could not be read: {' '.join(said)}"]
        tags += [json.loads(x.removeprefix(MARK))["tag"] for x in lines if x.startswith(MARK)]
    found = Claimed(parts, tags)
    return list(found.told()), list(found.wrong())

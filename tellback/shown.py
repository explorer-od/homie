"""Plays the tests that claim something, and says whether their runs show the trouble they name.

What a run shows is no proof. What it doesn't show was never tried, whatever the tag says.
"""

import ast
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

from tellback.claimed import LANGUAGES, Claimed, gather, play
from tellback.data import Data
from tellback.facts import LOOKS, RUN
from tellback.reader import FUNCTIONS

ANOTHERS = "another's data"


class Shown:
    """The claims of a project, next to what the runs of their tests show."""

    def __init__(self, root: Path, found: Claimed) -> None:
        self.root, self.found = root, found
        self.claims = [t for t in found.tags if t["tag"] == "proves"]
        self.runs: dict[str, list[Data]] = defaultdict(list)
        self.owner: list[str] = found.parts.table(RUN).get("owner", [])

    def play(self) -> Iterator[str]:
        """Play each test that claims something, and say what went wrong with that."""
        for name, language in self.found.parts.table(LANGUAGES).items():
            ends = tuple(language["files"])
            tests = {
                t["test"]: None for t in self.claims if t["test"].split("::")[0].endswith(ends)
            }
            if tests and "happened" not in language:
                yield f"{LANGUAGES}: [{name}] has no command “happened” to look at a run"
            elif tests:
                told, _, _ = play(self.root, language["happened"], [*tests])
                for one in (x["happened"] for x in told):
                    self.runs[one["test"].split("[")[0]].append(one)

    def wrong(self) -> Iterator[str]:
        """Each claim that its run doesn't bear out."""
        for test in dict.fromkeys(t["test"] for t in self.claims):
            if why := self.ended(self.runs[test]):
                yield f"{test}: it {why}, so it shows nothing"
        for tag in self.claims:
            test, kind = tag["test"], tag["kind"]
            if self.ended(self.runs[test]):
                continue
            seen = [r["seen"][kind] for r in self.runs[test] if r["seen"][kind]]
            if seen:
                self.found.shows[test, kind] = seen[0]
            else:
                yield f"{test}: its tag says “{kind}”, but {LOOKS[kind][1]}"
        yield from self.left_out()

    @staticmethod
    def ended(runs: list[Data]) -> str:
        """Why the runs of a test show nothing, if so. One bad case is enough."""
        results = {r["result"] for r in runs}
        if not results:
            return "was not played"
        return "failed" if "failed" in results else "was skipped" if "skipped" in results else ""

    def left_out(self) -> Iterator[str]:
        """Each operation that takes an owner, and that no test of a rule tried for two of them."""
        for rule in dict.fromkeys(t["rule"] for t in self.claims if t["kind"] == ANOTHERS):
            tests = self.found.tests(rule, ANOTHERS)
            runs = [r for t in tests for r in self.runs[t]]
            owned = {p for r in runs for p in r["owned"]}
            for crossed in sorted({p.rpartition(".")[0] for r in runs for p in r["crossed"]}):
                for left in self.operations(crossed):
                    if left not in owned:
                        yield f"{rule}, {ANOTHERS}: {left} was not tried for two owners"

    def operations(self, place: str) -> Iterator[str]:
        """The functions of a class that anybody may call, and that are told whose data it is."""
        file, _, name = place.partition("::")
        if not name.isidentifier():
            return
        for node in ast.walk(ast.parse((self.root / file).read_bytes())):
            if isinstance(node, ast.ClassDef) and node.name == name:
                for one in node.body:
                    if isinstance(one, FUNCTIONS) and not one.name.startswith("_"):
                        given = [*one.args.args, *one.args.kwonlyargs]
                        if {a.arg for a in given} & {*self.owner}:
                            yield f"{place}.{one.name}"


def shown(root: Path) -> tuple[list[str], list[str]]:
    """What is claimed in this project and what the runs show, and what is wrong with it."""
    found, why = gather(root)
    if not found:
        return [], [why]
    if wrong := [*found.wrong()]:
        return [*found.told()], wrong
    whole = Shown(root, found)
    wrong = [*whole.play()] or [*whole.wrong()]
    return [*found.told()], wrong

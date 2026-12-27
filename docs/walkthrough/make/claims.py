"""The register of claims: every hand-written sentence the page shows, where it comes from, and what proves it.

`by` names the sources of a sentence: a rule (`DOR-1`), a recorded run (`run:routes/good`), a gap (`g:speech`), words
in a spec (`paper:app/SPEC.md#Five screens`) or a place in the code (`harness/gate/gate.py#Gate.decide`).
"""

import hashlib
import re

from docs.walkthrough.make.code_map import Part
from docs.walkthrough.make.repo import Repo, words

RULE = re.compile(r"^(r:rule-\d+|[A-Z]{2,4}-\d+)$")
REAL = "docs/walkthrough/tests/test_real_server.py::"
GAPS = "docs/walkthrough/tests/test_gaps.py::test_wlk14_gap_"
STATES = {
    "verified": "Verified",
    "unproved": "Has a test, not run for these files",
    "fault": "Known fault",
    "read": "Read in the code",
    "planned": "Planned",
    "open": "Not planned anywhere",
    "ours": "Our explanation",
    "failing": "Its test fails",
}
"""From what a sentence is known."""
WORST = ("failing", "unproved", "fault", "planned", "open", "verified", "read")


class UnknownSourceError(Exception):
    """A sentence names a source that is not there."""


def reviewed(repo: Repo, part: Part) -> str:
    """A short number for the source of one function. It changes with every letter."""
    lines = repo.read(str(part["file"])).split("\n")[part["line"] - 1 : part["end"]]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()[:8]


class Claims:
    """Collects the sentences and works out what stands behind each."""

    def __init__(self, repo: Repo, parts: dict[str, Part], evidence: dict) -> None:
        """Take the map of the code, and the results of the last test run."""
        self.repo, self.parts, self.evidence = repo, parts, evidence
        self.gaps = {gap["id"]: gap for gap in words("gaps")["gaps"]}
        self.promises: dict[str, list[tuple[int, dict]]] = {}
        for number, promise in enumerate(words("promises")["promises"]):
            for run in promise["runs"]:
                self.promises.setdefault(run, []).append((number, promise))
        self.all: dict[str, dict] = {}

    # ---- sources

    def _results(self, tests: list[str]) -> str:
        """The state of a sentence whose tests these are."""
        known = {self.evidence["tests"].get(test) for test in tests}
        return "failing" if "failed" in known else "verified" if known == {"passed"} else "unproved"

    def _rule(self, name: str) -> tuple[str, list[str], str]:
        key = name if name.startswith("r:") else f"r:{name}"
        if key not in self.parts:
            raise UnknownSourceError(name)
        part = self.parts[key]
        tests = [f"{self.parts[x]['file']}::{self.parts[x]['name']}" for x in part.get("tests", [])]
        return (self._results(tests) if tests else "planned"), tests, key

    def _run(self, name: str) -> tuple[str, list[str], str]:
        if name not in self.promises:
            raise UnknownSourceError(f"run:{name}")
        tests, fault = [], False
        for number, promise in self.promises[name]:
            fault = fault or "gap" in promise
            kind = (
                "a_known_fault_is_still_there"
                if "gap" in promise
                else "homie_does_what_its_specs_say"
            )
            tests.append(f"{REAL}test_wlk11_{kind}[{name}-{number}]")
        state = self._results(tests)
        return ("fault" if fault and state == "verified" else state), tests, f"run:{name}"

    def _gap(self, name: str) -> tuple[str, list[str], str]:
        if name not in self.gaps:
            raise UnknownSourceError(f"g:{name}")
        gap = self.gaps[name]
        tests = (
            [f"{GAPS}{name.replace('-', '_')}"]
            if gap["how"] == "test"
            else list(gap.get("tests", []))
        )
        for run in gap.get("runs", []):
            tests += self._run(run)[1]
        state = self._results(tests) if tests else "read"
        if state in {"failing", "unproved"}:
            return state, tests, f"g:{name}"
        if gap["state"] == "unbuilt":
            planned = gap["spec"] or gap["how"] == "document"
            return ("planned" if planned else "open"), tests, f"g:{name}"
        return ("fault" if tests else state), tests, f"g:{name}"

    def _code(self, name: str) -> tuple[str, list[str], str]:
        for key in (f"d:{name}", f"c:{name}", f"m:{name}"):
            if key in self.parts:
                ran = self.evidence["ran"].get(name, [])
                return "read", [self.evidence["names"][x] for x in ran], key
        file, _, constant = name.partition("#")
        if f"m:{file}" in self.parts and f"\n{constant} = " in self.repo.read(file):
            return "read", [], f"m:{file}"
        raise UnknownSourceError(name)

    def source(self, name: str) -> tuple[str, list[str], str]:
        """What one source is worth: the state it gives, its tests, and what to open."""
        if RULE.match(name):
            return self._rule(name)
        kind, _, rest = name.partition(":")
        if kind == "run":
            return self._run(rest)
        if kind == "g":
            return self._gap(rest)
        if kind == "paper":
            file, _, find = rest.partition("#")
            if "stale" in self.repo.place(file, find, "a sentence"):
                raise UnknownSourceError(name)
            state = "planned" if "not built" in self.repo.read(file) else "read"
            return state, [], f"p:{file}"
        return self._code(name)

    # ---- sentences

    def add(self, key: str, says: str, by: list[str]) -> None:
        """Keep one sentence. The weakest thing said about it decides its state."""
        found = [self.source(name) for name in by]
        states = [state for state, _, _ in found]
        state = next(state for state in WORST if state in states) if found else "ours"
        tests = sorted({test for one, tests, _ in found if one != "read" for test in tests})
        ran = sorted({test for one, tests, _ in found if one == "read" for test in tests})
        self.all[key] = {
            "says": says,
            "by": [x for _, _, x in found],
            "state": state,
            "tests": tests,
        }
        if ran and not tests:
            self.all[key]["ran"] = ran

    def make(self) -> dict[str, dict]:
        """Every sentence of every file in `words/`."""
        for key, (says, by) in words("steps")["told"].items():
            self.add(f"step:{key}", says, by)
        for flow, steps in words("steps")["why"].items():
            for step, told in steps.items():
                self.add(f"why:{flow}.{step}", f"{told['why']} {told['without']}", [])
        for route in words("routes")["routes"]:
            self.add(f"route:{route['id']}", f"{route['name']}. {route['why']}", route["by"])
        for scene in words("scenarios")["scenarios"]:
            for number, (says, by) in enumerate(scene["tells"]):
                self.add(f"scene:{scene['id']}.{number}", says, by)
        for number, stop in enumerate(words("guide")["stops"], 1):
            self.add(f"guide:{number}", f"{stop['say']} {stop['more']}", stop["by"])
        self._places()
        self._flows()
        self._parts()
        for name, gap in self.gaps.items():
            self.add(f"gap:{name}", gap["today"], [f"g:{name}"])
        return self.all

    def _places(self) -> None:
        for point in words("touchpoints")["points"]:
            for what, (says, by) in point["says"].items():
                self.add(f"point:{point['id']}.{what}", says, by)
        for step in words("touchpoints")["inside"]:
            self.add(f"patch:{step['id']}", step["title"], step["by"])
            for number, (says, by) in enumerate(step["wrong"]):
                self.add(f"patch:{step['id']}.{number}", says, by)

    def _flows(self) -> None:
        for way in words("flows")["ways"]:
            self.add(f"flow:{way['id']}", way["what"], way["by"])
        for _, to, place, says in words("flows")["start"]:
            self.add(f"start:{to}", says, [place])
        for name, says, _, by in words("flows")["ends"]:
            self.add(f"end:{name}", says, by)

    def _parts(self) -> None:
        for kind in ("departments", "machines"):
            for one in words("machines")[kind]:
                self.add(f"{kind[:-1]}:{one['id']}", one["job"], one["by"])
        for name, told in words("functions")["functions"].items():
            if f"d:{name}" not in self.parts:
                continue
            self.add(f"function:{name}", told["does"], [name])
            if told["seen"] != reviewed(self.repo, self.parts[f"d:{name}"]):
                self.all[f"function:{name}"]["old"] = True
                self.repo.stale.append(f"{name} has changed since its sentence was written")


def counted(claims: dict[str, dict]) -> dict[str, int]:
    """How many sentences are in each state."""
    return {state: sum(one["state"] == state for one in claims.values()) for state in STATES}

"""How far a part has been thought through: which questions it answers, and what proves that.

A program finds the answers. It reads the code for places that deal with a question, asks a
recorded run of all tests which of them went there, and breaks each place on purpose in a copy.
"""

import ast
import fnmatch
import re
import tomllib
from collections import defaultdict
from pathlib import Path

from tellback.data import Data
from tellback.parts import Parts
from tellback.places import match, names, passed, places
from tellback.reader import FAKE, FUNCTIONS, sentence

HERE = Path(__file__).parent
STATES = ("open", "untested", "promised", "weak", "fake", "tested", "unknown", "proven", "skipped")
"""From worst to best. Only “proven” counts, and “skipped” isn't asked."""


def ran(run: Data, file: str, line: int) -> bool:
    """Whether a test ran this line, here or in a program that it started."""
    pairs = [run[k].get(file, []) for k in ("ran", "elsewhere")]
    return any(a <= line <= b for p in pairs for a, b in zip(p[::2], p[1::2], strict=True))


def inside(node: ast.ClassDef) -> set[int]:
    """The lines inside the functions of a class."""
    bodies = [x for f in node.body if isinstance(f, (ast.ClassDef, *FUNCTIONS)) for x in f.body]
    return {n for x in bodies for n in range(x.lineno, (x.end_lineno or x.lineno) + 1)}


class Health:
    """The questions of a project, and the answers of each of its parts."""

    def __init__(self, parts: Parts) -> None:
        self.parts, self.reader = parts, parts.reader
        whole = tomllib.loads((HERE / "questions.toml").read_text(encoding="utf-8"))
        for table, rows in parts.table(".tellback/questions.toml").items():
            whole[table] = {**whole.get(table, {}), **rows}
        self.asks, self.does, self.instead = whole["ask"], whole["does"], whole["instead"]
        self.leave, self.hold = whole["documents"]["leave"], whole.get("hold", {})
        self.levels = parts.table(".tellback/levels.toml")
        self.skips = parts.table(".tellback/skips.toml")

    # ---- what the code and the documents say

    def kinds(self, files: list[str]) -> list[str]:
        """What a part does, seen in the names that its code uses."""
        found = {n for f in files for n in names(self.reader.trees[f])}
        for file in files:
            for x in ast.walk(self.reader.trees[file]):
                if isinstance(x, ast.keyword) and x.arg:
                    found.add(x.arg)
        out: list[str] = []
        for kind, about in self.does.items():
            wanted: list[str] = []
            for name in about["names"]:
                table = name.removeprefix("types.")
                own = self.parts.types.get(table, {}).get("names", []) if table != name else [name]
                wanted += own
            if match(wanted, found):
                out.append(kind)
        return out

    def promises(self, folder: str) -> list[Data]:
        """Each line of a part's document that says how it behaves."""
        path, chapter = self.reader.header(folder), ""
        out: list[Data] = []
        for number, line in enumerate(self.reader.text(path).splitlines() if path else [], 1):
            if line.startswith("## "):
                chapter = line[3:].strip()
            told = re.match(r"(?:- |\| )(.+)", line)
            if not told or not chapter or chapter in self.leave or line.startswith("|---"):
                continue
            cells = [c.strip() for c in told[1].strip("| ").split("|")]
            rule = cells[0] if re.fullmatch(r"[A-Z]+-\d+", cells[0]) else ""
            says = sentence(cells[1]) if rule else ": ".join(sentence(c) for c in cells)
            if cells[0] not in ("Rule", "If"):
                out.append({"says": says, "file": path, "line": number, "rule": rule})
        return out

    def level(self, file: str) -> str:
        """The level of a test, by where its file is."""
        for name, level in self.levels.items():
            if any(fnmatch.fnmatch(file, p) for p in level["files"].split("|")):
                return name
        return ""

    def places(self, runs: list[Data]) -> dict[str, list[Data]]:
        """For each part, the places that deal with a question, and the tests that were there."""
        out: dict[str, list[Data]] = {}
        failed: dict[tuple[str, str, str], set[str]] = defaultdict(set)
        for run in runs:
            for file, fn, error in run["failed"]:
                failed[file, fn, error].add(run["test"])
        for folder, station in self.parts.stations.items():
            if not self.parts.areas.get(station["area"], {}).get("health", True):
                continue
            found: list[Data] = []
            for file in (f for f in station["files"] if f.endswith(".py")):
                tree = self.reader.trees[file]
                here = places(tree, self.asks)
                for (path, fn, error), tests in failed.items():
                    if path == file and (one := passed(tree, fn, error, self.asks)):
                        here.append({**one, "tests": sorted(tests)})
                logs = {p["fn"] for p in here if "told" in p["asks"]}
                for p in here:
                    p |= {"file": file, "id": f"{file}:{':'.join(map(str, p['at']))}"}
                    p["told"] = p["fn"] in logs
                    p.setdefault("tests", [r["test"] for r in runs if ran(r, file, p["first"])])
                found += here
            out[folder] = found
        return out

    # ---- the answers

    def answer(self, part: str, ask: str, found: list[Data], told: list[Data], runs: Data) -> Data:
        """What is known about one question of one part."""
        about = self.asks[ask]
        said = [p for p in told if re.search(about.get("promise", "$."), p["says"], re.IGNORECASE)]
        here = [p for p in found if ask in p["asks"]]
        said = [dict(p) for p in said]
        for p in said:
            p["tests"] = [t for t, r in runs.items() if p["rule"] and r["rule"] == p["rule"]]
        state = "open"
        if ask in self.skips.get(part, {}):
            state = "skipped"
        elif here:
            state = min(map(self.place, here), key=STATES.index)
        elif not all(f.endswith(".py") for f in self.parts.stations[part]["files"]):
            state = "unknown"
        elif said:
            state = "tested" if any(p["tests"] for p in said) else "promised"
        return {
            "id": ask,
            "state": state,
            "why": self.skips.get(part, {}).get(ask, ""),
            "places": [p["id"] for p in here],
            "promises": said,
        }

    def fakes(self, run: Data) -> list[str]:
        """What a test put in the place of something real, by its names, here and in its file."""
        file, name = run["test"].split("[")[0].split("::")[:2]
        out: set[str] = set()
        for path in {f for k in ("ran", "elsewhere") for f in run[k] if f in self.reader.trees}:
            for x in self.reader.trees[path].body:
                if isinstance(x, ast.ClassDef) and FAKE.search(x.name):
                    out |= {x.name} if any(ran(run, path, n) for n in inside(x)) else set()
        known = {getattr(x, "name", ""): x for x in ast.walk(self.reader.trees[file])}
        todo, seen = [name], set[int]()
        while todo:
            one = known.get(todo.pop())
            if one is None or id(one) in seen:
                continue
            seen.add(id(one))
            for x in names(one) | {a.arg for a in ast.walk(one) if isinstance(a, ast.arg)}:
                out |= {x} if FAKE.search(x) else set()
                todo.append(x)
        return sorted(out)

    @staticmethod
    def place(place: Data) -> str:
        """How well one place is proven."""
        fault = place.get("fault")
        if not place["tests"]:
            return "untested"
        if not fault or not fault["did"]:
            return "tested"
        return "weak" if not fault["by"] else "fake" if fault["fakes"] else "proven"

    def ran(self, runs: Data) -> Data:
        """Each test that ran, with how it ended, its level, and what it put in place of a part."""
        known = {t["id"]: t for t in self.parts.tests}
        tests: Data = {}
        for name, run in runs.items():
            test = known.get(name.split("[")[0])
            if test:
                seen = {"result": run["result"], "took": run["took"], "level": self.level(name)}
                seen["fakes"] = self.fakes(run)
                tests[name] = {**test, "id": name, "file": name.split("::")[0], **seen}
        return tests

    def tell(self, kept: Data) -> Data:
        """Everything the page shows about health. Without a run, it shows no answer at all."""
        runs = {r["test"]: r for r in kept.get("runs", [])}
        tests = self.ran(runs)
        found = self.places(list(runs.values()))
        out: Data = {}
        for part, here in found.items():
            files = self.parts.stations[part]["files"]
            if not files or not runs or all(f.endswith("__init__.py") for f in files):
                continue
            for p in here:
                if fault := kept.get("faults", {}).get(p["id"]):
                    by = tests.get(fault["by"], {})
                    p["fault"] = {**fault, "fakes": by.get("fakes", [])}
                else:
                    p["fault"] = None
            does, told = self.kinds([f for f in files if f.endswith(".py")]), self.promises(part)
            asked = [
                q
                for q, a in self.asks.items()
                if set(a.get("to", does)) & set(does) or "to" not in a
            ]
            rows = [self.answer(part, q, here, told, tests) for q in asked]
            counted = [r for r in rows if r["state"] != "skipped"]
            shaky = [r["id"] for r in counted if self.asks[r["id"]].get("serious")
                     and STATES.index(r["state"]) <= STATES.index("fake")]  # fmt: skip
            out[part] = {
                "does": does,
                "tests": self.covering(part, files, here, runs, tests),
                "places": {p["id"]: p for p in here},
                "asks": rows,
                "proven": sum(r["state"] == "proven" for r in counted),
                "of": len(counted),
                "attention": shaky,
                "left": sum(bool(p["tests"] and not p["fault"]) for p in here),
                "least": self.hold.get(part, 0),
            }
        order = {name: i for i, name in enumerate(tests)}
        for one in out.values():
            one["tests"] = [[order[t], how] for t, how in one["tests"].items()]
            for p in [*one["places"].values(), *(x for a in one["asks"] for x in a["promises"])]:
                p["tests"] = [order[t] for t in p["tests"] if t in order]
        used = {t["file"] for t in tests.values()} | {
            f for p in out for f in self.parts.stations[p]["files"]
        }
        return {
            "files": {f: self.reader.text(f) for f in sorted(used)},
            "measured": {k: v for k, v in kept.items() if k not in ("runs", "faults", "prints")},
            "tests": list(tests.values()),
            "levels": self.levels,
            "asks": {q: {"name": a["name"], "asks": a["asks"], "serious": bool(a.get("serious"))}
                     for q, a in self.asks.items()},
            "does": self.does,
            "parts": out,
        }  # fmt: skip

    def covering(
        self, part: str, files: list[str], here: list[Data], runs: Data, tests: Data
    ) -> dict[str, str]:
        """Each test that has to do with a part, and how closely."""
        noticed = {p["fault"]["by"] for p in here if p["fault"]}
        rules = {r["id"] for r in self.parts.stations[part]["rules"]}
        out: Data = {}
        for name, test in tests.items():
            run = runs[name]
            if name in noticed:
                out[name] = "noticed"
            elif any(f == file for f, _ in run["asked"] for file in files):
                out[name] = "asked"
            elif any(f in run["ran"] or f in run["elsewhere"] for f in files):
                out[name] = "ran"
            elif test["rule"] in rules:
                out[name] = "named"
        return out

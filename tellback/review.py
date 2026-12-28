"""Compares two versions of a project: the same tests, played on the old code and on the new.

Nothing here is written by anyone but the runs. The six fields of the change stand beside it.
"""

import fnmatch
import re
import shutil
import tempfile
import time
from collections import Counter
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from tellback.branches import branches
from tellback.compare import walks
from tellback.data import Data
from tellback.evidence import collect, edited_cases, hunks, key, recall, remember, summary, unrun
from tellback.fields import Fields, read
from tellback.health import Health
from tellback.live import Live
from tellback.parts import Parts
from tellback.promises import attention, ledger, note, rules
from tellback.reader import git
from tellback.roles import boundary, classify
from tellback.roles import rules as file_rules
from tellback.story import Story
from tellback.traceability import matrix

VARIES = re.compile(r"\b(?=\w*\d)[\w.-]+\b")
"""A number or a code. It is another one in each run, so it says nothing about a change."""
SHOWN = ("part", "file", "line", "fn", "says", "asks", "tests", "fault")
ROUNDS = 2
"""How often a route that differs is played again on both versions."""


def copy(root: Path, commit: str, into: Path) -> Path:
    """One version of the project in a folder of its own. The project itself isn't touched."""
    git(root, "clone", "-q", "--shared", "--no-checkout", str(root), str(into))
    git(into, "checkout", "-q", "--detach", commit)
    return into


def base_of(root: Path) -> str:
    """What a change is compared with, if nobody says: as the project's own list has it."""
    return Parts(root).types.get("changes", {}).get("base", "HEAD")


def shape(log: list[Data]) -> Counter[str]:
    """The lines of the program's own log, without what differs from run to run."""
    lines = (x["what"] for x in log)
    return Counter(VARIES.sub("…", x) for x in lines)


def lines(change: Data | None) -> list[Data]:
    """Every line of a change file, whatever field it is in."""
    return [x for r in change["fields"].values() for x in r] + change["examples"] if change else []


def worst(results: Iterable[str]) -> str:
    """How a test ended that ran with several values: passed only if every one did."""
    seen = set(results)
    return next((r for r in ("failed", "skipped", "passed") if r in seen), "")


def routes(news: Data) -> dict[str, Data]:
    """Every route of a set of runs, by its test."""
    typed = {k for k, v in news["kinds"].items() if v.get("typed")}
    return {
        r["test"]: {**r, "scenario": s["title"], "typed": r["kind"] in typed}
        for s in news["scenarios"]
        for r in s["routes"]
    }


def sign(route: Data) -> str:
    """What a route did, without what differs from run to run by nature."""
    codes = [x["code"] for x in route["steps"]]
    log = sorted(shape(route.get("log", [])).elements())
    return repr((route.get("ends"), route["result"], bool(route.get("differs")), codes, log))


def told(route: Data | None) -> Data:
    """The few things about a route that a person compares."""
    if route is None:
        return {"ends": "", "result": "not run", "why": "", "differs": "", "there": ""}
    there = [x["returned"] or "nothing" for x in route.get("looks", [])]
    return {**{k: route.get(k, "") for k in ("ends", "result", "why", "differs")},
            "there": ", ".join(there)}  # fmt: skip


def way(old: Data | None, new: Data) -> Data:
    """One route before and now, and what is different about it."""
    past = old if old and old["steps"] else None
    a, b = shape(past["log"] if past else []), shape(new["log"] if past else [])
    codes = [[x["code"] for x in r["steps"]] for r in (past or new, new)]
    before, now = told(old), told(new)
    return {
        "test": new["test"],
        "title": new["title"],
        "scenario": new["scenario"],
        "was": before,
        "now": now,
        "steps": codes[0] != codes[1],
        "added": sorted((b - a).elements()),
        "gone": sorted((a - b).elements()),
        "other": sign(old) != sign(new) if old else True,
        "varies": False,
    }


class Review:
    """What a change does, seen in runs of the same tests on both versions."""

    def __init__(self, root: Path, base: str, head: str, say: Callable[[str], None]) -> None:
        self.root, self.say, self.against = root, say, base
        if head:
            head = git(root, "rev-parse", "--verify", f"{head}^{{commit}}").strip()
        self.folder = Path(tempfile.mkdtemp(prefix="tellback-review-"))
        self.base = git(root, "merge-base", base, head or "HEAD").strip()
        self.new = copy(root, head, self.folder / "new") if head else root
        self.head = head

    def close(self) -> None:
        """Throw the copies away."""
        shutil.rmtree(self.folder, ignore_errors=True)

    def changed(self) -> list[Data]:
        """Each changed file: how much, and of which kind."""
        rows = git(self.new, "diff", "--numstat", "-M", "-z", self.base).split("\0")
        out: list[Data] = []
        at = 0
        while at < len(rows) and rows[at]:
            more, less, path = rows[at].split("\t")
            if not path:  # renamed: the two names follow
                path, at = rows[at + 2], at + 2
            out.append({"file": path, "more": int(more) if more.isdigit() else 0,
                        "less": int(less) if less.isdigit() else 0})  # fmt: skip
            at += 1
        new = git(self.new, "ls-files", "-z", "-o", "--exclude-standard").split("\0")
        out += [{"file": f, "more": len((self.new / f).read_text(errors="replace").splitlines()),
                 "less": 0} for f in new if f]  # fmt: skip
        return out

    @staticmethod
    def lend(story: Story, to: Path) -> None:
        """Copy the scenarios of one version into another, with the lists that they need.

        The code beside them stays: that is what is compared.
        """
        scenes = {str(Path(f).parent) for f in story.scenarios()}
        for file in story.reader.files:
            place = Path(file)
            test = story.reader.is_test(file) or place.name in ("conftest.py", "__init__.py")
            if file.startswith(".tellback/") or (test and str(place.parent) in scenes):
                (to / file).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(story.root / file, to / file)

    def play(self, live: Live, tests: list[str]) -> None:
        """Play these scenarios of one version."""
        if wrong := live.play(tests):
            self.say(f"{live.name}: {wrong}")

    def live(self, root: Path, name: str) -> Live:
        """One version, which says what it is doing."""

        def follow(kind: str, news: Data) -> None:
            if kind == "run" and "station" not in news:
                self.say(f"{name}: {news['says']}")

        return Live(root, follow, name=self.root.name)

    def borrow(self, old: Path) -> list[str]:
        """Give a version without its own lists today's, and say which needed them."""
        borrowed: list[str] = []
        for label, path in (("base", old), ("head", self.new)):
            if not (path / ".tellback").exists() and (self.root / ".tellback").exists():
                shutil.copytree(self.root / ".tellback", path / ".tellback")
                borrowed.append(label)
        return borrowed

    def before(self, old: Path, *, fresh: bool) -> Data:
        """The suite on the old code. A commit doesn't change, so it is measured once."""
        live = self.live(old, "Base suite")
        lists = live.story.reader.text(".tellback/languages.toml")
        file = live.kept.with_name(f"suite-{key([str(self.root), self.base, lists])}.json")
        if not fresh and (had := recall(file)):
            self.say(f"Base suite: unchanged since {had['when']}, so it isn't run again")
            return had
        self.say("Base suite: Running the old code's tests")
        batch = collect(live)
        remember(file, batch)
        return batch

    def suites(self, old: Path, extra: Path | None, *, quick: bool, fresh: bool) -> Data:
        """Both versions' own tests, and a reviewer's own file on the new code."""
        if quick:
            none: Data = {"complete": False, "suite": [], "runs": []}
            return {"base": none, "head": none}
        out = {"base": self.before(old, fresh=fresh)}
        out["head"] = collect(self.live(self.new, "Head suite"))
        if extra:
            out["probe"] = collect(self.live(self.new, "Reviewer"), extra)
        return out

    def both(self, old: Path) -> tuple[Live, Live]:
        """Play the same scenarios on the old code and on the new."""
        own = Story(self.new)
        if not own.scenarios():  # an older version, from before the project had scenarios
            own = Story(self.root)
            self.lend(own, self.new)
        self.lend(own, old)
        now, then = self.live(self.new, "New code"), self.live(old, "Old code")
        for live in (now, then):
            self.play(live, live.known())
        return now, then

    def tell(
        self, extra: Path | None = None, *, quick: bool = False, fresh: bool = False
    ) -> tuple[Live, Data]:
        """Everything about the change, as plain data for the page."""
        files = self.changed()
        old = copy(self.root, self.base, self.folder / "old")
        borrowed = self.borrow(old)
        removed, added = hunks(self.new, self.base, files)
        prior = file_rules(old)
        before_rules = {
            f["file"]: boundary(old, f["file"], str(Path(f["file"]).parent), prior) for f in files
        }
        edits = edited_cases(old, self.new, files)
        suites = self.suites(old, extra, quick=quick, fresh=fresh)
        evidence: Data = {
            "base": summary(suites["base"], removed),
            "head": summary(suites["head"], added),
            "borrowed": borrowed,
        }
        if extra and "probe" in suites:
            evidence["probe"] = summary(suites["probe"], added)
        now, then = self.both(old)
        told: Data = {
            "quick": quick,
            "editedCases": edits,
            "priorBoundaries": before_rules,
            "evidence": evidence,
            "when": time.strftime("%d %b %Y, %H:%M"),
            "base": self.base[:9],
            "head": git(self.new, "rev-parse", "--short=9", "HEAD").strip(),
            "files": files,
            "patches": self.patches(files),
            "ways": self.ways(then, now),
            "parts": self.parts(now, files),
        }
        told |= self.asked(then, now, suites["head"]["runs"], [f["file"] for f in files], told)
        told |= self.still(then, now, (removed, added), suites["head"], told)
        return now, told

    def patches(self, files: list[Data]) -> Data:
        """The changed lines of each file, as git tells them."""
        plain = ("diff", "--no-color", "--no-ext-diff", "--no-renames", self.base, "--")
        return {f["file"]: git(self.new, *plain, f["file"]) for f in files}

    def asked(self, then: Live, now: Live, runs: list[Data], paths: list[str], told: Data) -> Data:
        """What was asked for, what the change added or took away, and what to look at."""
        change = self.change(now, paths)
        quick = bool(told["quick"])
        named: set[str] = set() if quick else {t for x in lines(change) for t in x["tests"]}
        nothing: tuple[set[tuple[Any, ...]], list[Data]] = set(), []
        fresh, gone = nothing if quick else self.places(then, now, paths)
        results = {
            t: worst(r["result"] for r in runs if r["test"].split("[")[0] == t) for t in named
        }
        out: Data = {
            "change": change,
            "results": results,
            "asks": gone + self.probed(now, fresh, runs),
            "formats": [
                c["format"] for c in now.story.parts.contracts.values() if c["file"] in paths
            ],
        }
        out["look"] = self.look({**told, **out}, now)
        return out

    def still(
        self, then: Live, now: Live, lines: tuple[Data, Data], head: Data, told: Data
    ) -> Data:
        """Walkthroughs before and after, changed rules, and what is left for a person."""
        cases = told["evidence"]["head"]["cases"]
        known = {c["id"] for c in told["evidence"]["base"]["cases"]}
        edited = set(told["editedCases"]) | {c["id"] for c in cases if c["id"] not in known}
        rows = matrix(self.new, now.story.stations, cases)
        seen = {
            "sides": [told["evidence"]["base"]["cases"], cases],
            "reads": self.reads(then, now, [f["file"] for f in told["files"]]),
        }
        stations = now.story.stations

        def part(file: str) -> str:
            found = now.story.parts.station(file)
            return str(stations.get(found, {}).get("name", found))

        out: Data = {
            "requirements": rows,
            "walks": walks(told["ways"], then.news(), now.news(), lines, seen),
            "rules": rules(
                then.story.stations, stations, rows, None if told["quick"] else cases, edited
            ),
            "unrun": {} if told["quick"] else unrun(self.new, lines[1], head),
            "branches": branches(self.root, self.against, part),
        }
        whole = {**told, **out}
        return {**out, "attention": attention(whole), "ledger": ledger(whole), "note": note(whole)}

    @staticmethod
    def reads(then: Live, now: Live, paths: list[str]) -> Data:
        """For each walkthrough, the changed files that it opened and that aren't Python."""
        data = {p for p in paths if not p.endswith(".py")}
        out: dict[str, set[str]] = {}
        for live in (then, now):
            for test, run in live.runs.items():
                if found := data & set(run["used"]):
                    out.setdefault(test, set()).update(found)
        return out

    # ---- the same tests on both versions

    def ways(self, then: Live, now: Live) -> list[Data]:
        """Each route, before and now. What differs is played again.

        When both versions can end in the same way, the change isn't what made the difference.
        """
        old, new = routes(then.news()), routes(now.news())
        ways = [way(old.get(t), r) for t, r in new.items() if r["steps"] and not r["typed"]]
        seen = [{t: {sign(r)} for t, r in x.items()} for x in (old, new)]
        for _ in range(ROUNDS):
            doubt = sorted(
                {w["test"].split("[")[0] for w in ways if w["other"]}
                & {t.split("[")[0] for t in old}
            )
            if not doubt:
                break
            self.say(f"Playing {len(doubt)} tests again, to see whether they always differ")
            for live, had in zip((then, now), seen, strict=True):
                self.play(live, doubt)
                for test, route in routes(live.news()).items():
                    had.setdefault(test, set()).add(sign(route))
            for one in ways:
                signs = [had.get(one["test"], set()) for had in seen]
                if one["other"] and one["test"] in old and signs[0] & signs[1]:
                    one |= {"varies": True, "other": False}
        return ways

    # ---- what the change touches, and what was asked

    @staticmethod
    def parts(live: Live, files: list[Data]) -> list[Data]:
        """The parts that the changed files belong to, the most changed first."""
        story = live.story
        out: dict[str, Data] = {}
        overrides = file_rules(live.root)
        for one in files:
            file = one["file"]
            test = story.reader.is_test(file) or Path(file).name == "conftest.py"
            known = file in story.reader.files
            place = story.parts.station(file) if known else str(Path(file).parent)
            new: Data = {"id": place, "code": 0, "tests": 0, "words": 0, "files": []}
            part = out.setdefault(place, new)
            role, _ = classify(file, overrides, test=test)
            kind = {"tests": "tests", "runtime": "code"}.get(role, "words")
            part[kind] += one["more"] + one["less"]
            part["files"].append(file)
        return sorted(out.values(), key=lambda p: (-p["code"], -p["tests"], p["id"]))

    def change(self, live: Live, paths: list[str]) -> Data | None:
        """The six fields of this change, held against the request, the code and the tests."""
        pattern = live.story.types.get("changes", {}).get("files", "")
        found = [p for p in paths if pattern and fnmatch.fnmatch(p, pattern)]
        if not found:
            return None
        story = live.story
        told = read(story.reader.text(found[0]))
        rules = {r["id"] for s in story.stations.values() for r in s["rules"]}
        fields = Fields(story.reader, rules, story.tests)
        wrong = fields.wrong(found[0], told)
        for one in lines(told):
            one["tests"] = fields.ids(one["tests"])
        return {**told, "file": found[0], "wrong": wrong}

    @staticmethod
    def found(live: Live, paths: list[str], runs: list[Data]) -> dict[tuple[Any, ...], Data]:
        """The places in these files that deal with a question, by what they do."""
        out: dict[tuple[Any, ...], Data] = {}
        for part, places in Health(live.story.parts).places(runs).items():
            for p in (p for p in places if p["file"] in paths):
                out.setdefault((p["file"], p["fn"], p["says"]), {**p, "part": part, "fault": None})
        return out

    def places(
        self, then: Live, now: Live, paths: list[str]
    ) -> tuple[set[tuple[Any, ...]], list[Data]]:
        """The places that are new, and those that are gone."""
        old, new = self.found(then, paths, []), self.found(now, paths, [])
        gone = [{"is": "gone", **{k: old[x][k] for k in SHOWN}} for x in old.keys() - new.keys()]
        return new.keys() - old.keys(), gone

    def probed(self, now: Live, fresh: set[tuple[Any, ...]], runs: list[Data]) -> list[Data]:
        """Break each new place on purpose, and see whether a test notices."""
        if not fresh:
            return []
        self.say(f"Breaking {len(fresh)} new places on purpose, to see whether a test notices")
        seen = self.found(now, sorted({f for f, *_ in fresh}), runs)
        rows = [seen[x] for x in fresh if x in seen]
        now.probe(rows)
        return [{"is": "new", **{k: r[k] for k in SHOWN}} for r in rows]

    @staticmethod
    def look(whole: Data, live: Live) -> list[Data]:
        """What a person should look at first, the most serious on top."""
        change, ways = whole["change"], whole["ways"]
        bad = [
            f"“{w['title']}” passed with the old code, and fails now"
            for w in ways
            if w["was"]["result"] == "passed" and w["now"]["result"] != "passed"
        ]
        if change is None and any(w["other"] and w["was"]["result"] != "not run" for w in ways):
            bad.append("Something goes another way now, and no change file says why")
        warn = [f"The message format {f} was changed" for f in whole["formats"]]
        if change:
            bad += change["wrong"]
            bad += [f"The test {t.split('::')[1]} {how or 'did not run'}"
                    for t, how in whole["results"].items() if how != "passed"]  # fmt: skip
            touches = change["fields"].get("Touches", [])
            named = " ".join(x["says"] + x["from"] for x in touches).casefold()
            for part in (p for p in whole["parts"] if p["code"]):
                name = live.story.stations.get(part["id"], {}).get("name", part["id"])
                if name.casefold() not in named and part["id"].casefold() not in named:
                    warn.append(f"{name} was changed, and “Touches” doesn't name it")
        for one in whole["asks"]:
            if one["is"] == "gone":
                warn.append(f"{one['fn']} no longer {one['says']}")
            elif not one["fault"] or not one["fault"]["by"]:
                warn.append(f"{one['fn']} now {one['says']}, and no test notices if that breaks")
        return [{"kind": "bad", "says": x} for x in bad] + [
            {"kind": "warn", "says": x} for x in warn
        ]

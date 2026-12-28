"""Measures what the health of the parts rests on: a run of all tests, and faults put in on purpose.

It is kept in the user's own cache folder. What was seen with other code than now doesn't count.
"""

import json
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

from tellback.data import Data
from tellback.faults import Faults
from tellback.health import Health


class Measure:
    """The last run of all tests, and what the tests noticed."""

    def __init__(self, kept: Path, print_of: Callable[[list[str]], str]) -> None:
        self.kept, self.print_of = kept, print_of
        self.all: Data = json.loads(kept.read_text(encoding="utf-8")) if kept.is_file() else {}
        self.prints: dict[str, str] = {}

    def save(self) -> None:
        """Keep it for the next time."""
        self.kept.parent.mkdir(parents=True, exist_ok=True)
        self.kept.write_text(json.dumps(self.all, ensure_ascii=False), encoding="utf-8")
        self.kept.chmod(0o600)

    def begin(self, version: dict[str, object]) -> None:
        """Forget the last run. The faults stay, as long as their file does."""
        self.started = time.time()
        self.all = {"when": time.strftime("%d %b, %H:%M"), **version, "runs": [],
                    "faults": self.all.get("faults", {}), "prints": {}}  # fmt: skip

    def add(self, run: Data) -> None:
        """Keep what one test ran."""
        self.all["runs"].append(run)
        for file in self.files(run):
            self.all["prints"].setdefault(file, self.print_of([file]))

    def end(self) -> None:
        """The run is over."""
        self.all["took"] = round(time.time() - self.started, 1)
        self.save()

    @staticmethod
    def files(run: Data) -> set[str]:
        """Every file of the project that a test used, with its own."""
        return {run["test"].split("::")[0], *run["used"], *run["ran"], *run["elsewhere"]}

    def true(self) -> Data:
        """What still holds: runs and faults whose files are the same as they were."""
        if not self.all:
            return {}
        now = {f: self.print_of([f]) for f in self.all["prints"]}
        same = {f for f, was in self.all["prints"].items() if now[f] == was}
        runs = [r for r in self.all["runs"] if self.files(r) <= same]
        faults = {
            k: v
            for k, v in self.all["faults"].items()
            if all(self.print_of([f]) == was for f, was in v["rests"].items())
        }
        gone = sorted({r["test"] for r in self.all["runs"]} - {r["test"] for r in runs})
        return {**self.all, "runs": runs, "faults": faults, "gone": gone}

    def wanted(self, told: Data, parts: list[str]) -> Iterator[Data]:
        """The places of these parts that no fault has been put into yet, where a test comes by."""
        seen: set[Any] = set()
        for part in parts:
            for one in told["parts"].get(part, {"places": {}})["places"].values():
                if one["tests"] and not one["fault"] and one["id"] not in seen:
                    seen.add(one["id"])
                    yield one

    def fault(self, place: Data, found: Data, tests: list[str], prints: dict[str, str]) -> None:
        """Keep what came of one fault, with the code and the tests that it rests on."""
        rests = [found["by"]] if "::" in found["by"] else tests
        files = {place["file"], *(t.split("::")[0] for t in rests)}
        self.all["faults"][place["id"]] = {
            **found,
            "rests": {f: prints[f] for f in sorted(files)},
            "when": time.strftime("%d %b, %H:%M"),
        }

    def break_parts(
        self,
        root: Path,
        health: Health,
        parts: list[str],
        command: Callable[[list[str]], list[str]],
        say: Callable[[str], None],
    ) -> None:
        """Put a fault into each of these places, in copies of the project."""
        kept = self.true()
        told, took = health.tell(kept), {r["test"]: r["took"] for r in kept.get("runs", [])}
        ids, work = [t["id"] for t in told["tests"]], list(self.wanted(told, parts))
        if not work:
            return
        used = {p["file"] for p in work} | {t.split("::")[0] for t in ids}
        prints = {f: self.print_of([f]) for f in used}  # now, because the copies are made now
        faults = Faults(root, health.reader.files, command)

        def quick(test: str) -> float:
            return took[test]

        try:
            jobs = [
                (
                    p["file"],
                    p,
                    sorted((ids[t] for t in p["tests"]), key=quick),
                    health.instead,
                )
                for p in work
            ]
            for number, found in faults.all(jobs):
                place = work[number]
                self.fault(place, found, [ids[t] for t in place["tests"]], prints)
                noticed = "a test noticed" if found["by"] else "no test noticed"
                here = f"{place['fn']} {place['says']}"
                say(f"Broke place {number + 1} of {len(work)}: {here}. {noticed}")
                if number % 10 == 0:
                    self.save()
        finally:
            faults.close()
            self.save()

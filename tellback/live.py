"""Follows one checkout: reads it, plays its scenarios, and does so again when a file changes.

Recordings are kept in the user's own cache folder, never in the project.
"""

import hashlib
import json
import os
import shlex
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from pathlib import Path

from tellback.evidence import verify
from tellback.reader import git
from tellback.record import MARK
from tellback.story import Story

USUAL = "uv run python -m tellback open"
LONGEST_RUN = 300
"""Seconds after which a run is stopped."""


class Live:
    """One checkout: what its code says now, and what each scenario did when it last ran."""

    def __init__(self, root: Path, tell: Callable[[str, dict], None], *, name: str = "") -> None:
        origin = git(root, "remote", "get-url", "origin").strip().removesuffix(".git")
        self.root, self.tell = root, tell
        self.name = name or origin.rsplit("/", 1)[-1] or root.name
        self.playing = threading.Lock()
        self.allowed = False
        cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "tellback"
        self.kept = cache / f"v3-{hashlib.sha256(str(root).encode()).hexdigest()[:16]}.json"
        self.runs: dict[str, dict] = (
            json.loads(self.kept.read_text(encoding="utf-8")) if self.kept.is_file() else {}
        )
        self.stamps, self.head = self.look(), self.commit()
        self.pending = False
        self.invalid = ""
        self.recording = {}
        self.journey = None
        self.story = Story(root)

    # ---- what there is to show

    def known(self) -> list[str]:
        """Every test that plays a scenario, in the order of its file."""
        files = set(self.story.scenarios())
        return [t["id"] for t in self.story.tests if t["id"].split("::")[0] in files]

    def news(self) -> dict:
        """Everything the page shows, from the code now and the last run of each test."""
        known = self.known()
        fingerprint = self.print_of(self.look())
        order = {test: i for i, test in enumerate(known)}
        runs = [
            {**r, "old": bool(self.invalid) or r["print"] != fingerprint}
            for r in sorted(
                (r for r in self.runs.values() if r["test"].split("[")[0] in order),
                key=lambda r: order[r["test"].split("[")[0]],
            )
        ]
        try:
            data = self.story.tell(runs)
        except (KeyError, StopIteration, IndexError, ValueError, OSError):
            if not any(r["old"] for r in runs):
                raise
            self.invalid = "Outdated recording cannot be mapped to this revision. Run again."
            data = self.story.tell([])
        if self.story.types.get("verification", {}).get("tests"):
            evidence = self.journey
            if not evidence or evidence["snapshot"] != fingerprint:
                evidence = {
                    "passed": False,
                    "summary": "Independent tests pending for this snapshot.",
                }
            data["journey"] = evidence
        stale = any(r["old"] for r in runs)
        if self.invalid:
            data["problems"].append(self.invalid)
        state = "Results stale" if stale or self.invalid else "Live, watching this folder"
        return {
            **data,
            "name": self.name,
            "state": state,
            "revision": self.head.splitlines()[0] if self.head else "",
            "snapshot": fingerprint,
        }

    @staticmethod
    def print_of(files: dict[str, str]) -> str:
        """Include names and content so that additions, moves and removals count."""
        return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()

    # ---- playing tests

    def play(self, tests: list[str], *, verify_all: bool = False) -> str:
        """Play tests with the project's own command. It says what went wrong, if anything."""
        with self.playing:
            if not tests:
                return "No labelled tests found. Add Scenario to a test module docstring."
            snapshot = self.look()
            if snapshot != self.stamps or self.commit() != self.head:
                return "Checkout changed. Wait for the page to refresh and try again."
            self.recording = {}
            for file in dict.fromkeys(t.split("::")[0] for t in tests):
                batch = [t for t in tests if t.split("::")[0] == file]
                try:
                    wrong = self.run(self.command(file, batch), len(batch))
                except (OSError, ValueError, KeyError, StopIteration) as exc:
                    wrong = f"Recorder could not complete {file} ({type(exc).__name__}). Check the language metadata."
                if wrong:
                    self.invalid = wrong
                    return wrong
            missing = set(tests) - {name.split("[")[0] for name in self.recording}
            if missing:
                self.invalid = "Incomplete recording. Missing tests: " + ", ".join(sorted(missing))
                return self.invalid
            verification = self.story.types.get("verification", {})
            cases = verification.get("tests", [])
            evidence = None
            if verify_all and cases:
                self.tell("run", {"says": "Running independent tests…"})
                evidence = verify(self.root, cases, verification.get("runner", "pytest"))
            if self.look() != snapshot or self.commit() != self.head:
                self.invalid = "Inputs changed during execution. Discarded the incomplete run."
                return self.invalid
            known = set(self.known())
            updated = {k: v for k, v in self.runs.items() if k.split("[")[0] in known - set(tests)}
            fingerprint = self.print_of(snapshot)
            for name, record in self.recording.items():
                updated[name] = {
                    **record,
                    "print": fingerprint,
                    "when": time.strftime("%d %b, %H:%M:%S"),
                }
            self.kept.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w", dir=self.kept.parent, delete=False, encoding="utf-8"
            ) as tmp:
                json.dump(updated, tmp, ensure_ascii=False)
            os.replace(tmp.name, self.kept)
            if evidence:
                self.journey = {**evidence, "snapshot": fingerprint}
            self.runs = updated
            self.invalid = ""
            if evidence and not evidence["passed"]:
                return evidence["summary"]
        return ""

    def command(self, file: str, tests: list[str]) -> list[str]:
        """The command that the project wrote down. Nothing from the page is ever part of it."""
        for language in self.story.reader.languages.values():
            if Path(file).suffix in language["files"]:
                words = shlex.split(language["record"])
                words[0] = sys.executable if words[0] == "python" else words[0]
                return [x for word in words for x in (tests if word == "{tests}" else [word])]
        raise ValueError(f".tellback/languages.toml has no command for {file}")

    def run(self, command: list[str], many: int) -> str:
        """Start one command and follow what it writes. It says what went wrong, if anything."""
        said: list[str] = []
        begun, done, title = time.time(), 0, ""
        started = subprocess.Popen(  # noqa: S603
            command,
            cwd=self.root,
            env={
                **os.environ,
                "PYTHONPATH": os.pathsep.join(
                    filter(
                        None, (str(Path(__file__).resolve().parents[1]), os.getenv("PYTHONPATH"))
                    )
                ),
            },
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
        )
        clock = threading.Timer(LONGEST_RUN, started.kill)
        clock.start()
        for line in started.stdout or ():
            if not line.startswith(MARK):
                said.append(line)
                continue
            news = json.loads(line.removeprefix(MARK))
            if "started" in news:
                title = self.title(news["started"])
                self.tell("run", {"says": f"Running {done + 1} of {many}: {title}"})
            elif "at" in news:
                place = self.story.parts.station(news["at"])
                self.tell(
                    "run",
                    {
                        "says": f"{title}: {self.story.stations[place]['name']}, {news['ms']} ms",
                        "station": place,
                    },
                )
            else:
                done += 1
                result = news["done"]
                self.recording[result["test"]] = result
        clock.cancel()
        code = started.wait()
        if done and code in (0, 1):
            return ""
        missing = next((x for x in said if "ModuleNotFoundError" in x), "").lstrip("E ").strip()
        if missing:
            return f"{missing}. Start Tellback the way the project runs its tests: {USUAL}"
        why = (
            "it took too long"
            if time.time() - begun >= LONGEST_RUN
            else (
                next((x for x in reversed(said) if x.strip()), "") or f"it ended with {code}"
            ).strip()
        )
        return f"The tests could not be played: {why}"

    def title(self, test: str) -> str:
        """The title that a person gave a test."""
        return next(
            t["says"].rstrip(".")
            for t in self.story.tests
            if t["id"] == test.split("[", maxsplit=1)[0]
        )

    def look(self) -> dict[str, str]:
        """All Git-visible project files, including configuration and test setup."""
        out = {}
        names = git(self.root, "ls-files", "-z", "-co", "--exclude-standard")
        for name in filter(None, names.split("\0")):
            path = self.root / name
            try:
                if path.is_symlink():
                    out[name] = "link:" + os.readlink(path)
                elif path.is_file():
                    with path.open("rb") as stream:
                        out[name] = hashlib.file_digest(stream, "sha256").hexdigest()
            except FileNotFoundError:
                continue
        return out

    def commit(self) -> str:
        """Switching branches at the same commit also ends permission."""
        return git(self.root, "rev-parse", "--verify", "HEAD") + git(
            self.root, "branch", "--show-current"
        )

    def again(self) -> str | None:
        """Invalidate on detection. Only replay after a whole quiet poll."""
        now, head = self.look(), self.commit()
        moved = head != self.head
        if moved or now != self.stamps:
            config = ".tellback/languages.toml"
            if moved or now.get(config) != self.stamps.get(config):
                self.allowed = False
            self.stamps, self.head = now, head
            self.pending = True
            self.invalid = "Project changed. Previous results are stale."
            return self.invalid
        if not self.pending:
            return None
        self.pending = False
        try:
            self.story = Story(self.root)
        except (SyntaxError, StopIteration, KeyError, ValueError, OSError) as error:
            self.invalid = f"Cannot refresh the project: {error}"
            return self.invalid
        if not self.allowed:
            return "Run it to verify this checkout."
        tests = self.known()
        wrong = self.play(tests)
        if wrong:
            return wrong
        failed = sum(r["result"] != "passed" for r in self.runs.values())
        return f"Replayed {len(self.runs)} tests. {failed} failed or skipped."

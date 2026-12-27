"""Follows one checkout: reads it, plays its scenarios, and does so again when a file changes.

Recordings are kept in the user's own cache folder, never in the project.
"""

import hashlib
import json
import os
import shlex
import subprocess
import sys
import threading
import time
import tomllib
from collections.abc import Callable
from pathlib import Path

from tellback.reader import git
from tellback.record import MARK
from tellback.story import Story

FORMAT = 3
"""Goes up when a recording holds something new, so that older ones are left alone."""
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
        self.kept = cache / f"{hashlib.sha256(str(root).encode()).hexdigest()[:16]}-{FORMAT}.json"
        self.runs: dict[str, dict] = (
            json.loads(self.kept.read_text(encoding="utf-8")) if self.kept.is_file() else {}
        )
        self.stamps, self.head = self.look(), self.commit()
        self.story = Story(root)

    # ---- what there is to show

    def known(self) -> list[str]:
        """Every test that plays a scenario, in the order of its file."""
        files = set(self.story.scenarios())
        return [t["id"] for t in self.story.tests if t["id"].split("::")[0] in files]

    def news(self) -> dict:
        """Everything the page shows, from the code now and the last run of each test."""
        known = self.known()
        self.runs = {k: v for k, v in self.runs.items() if k.split("[")[0] in known}
        order = {test: i for i, test in enumerate(known)}
        runs = [
            {**r, "old": self.old(r)}
            for r in sorted(self.runs.values(), key=lambda r: order[r["test"].split("[")[0]])
        ]
        return {**self.story.tell(runs), "name": self.name, "state": "Live, watching this folder"}

    def print_of(self, files: list[str]) -> str:
        """A fingerprint of these files, to see later whether they changed."""
        whole = hashlib.sha256()
        for file in files:
            path = self.root / file
            whole.update(path.read_bytes() if path.is_file() else b"gone")
        return whole.hexdigest()

    def old(self, run: dict) -> bool:
        """Whether the code has changed since this run."""
        return run["print"] != self.print_of(run["files"])

    def ends(self) -> dict[str, tuple]:
        """How each test ended, to see whether a change changed it."""
        told = self.story.tell(list(self.runs.values()))
        return {
            r["test"]: (r["result"], r["ends"], [x["code"] for x in r["steps"]])
            for s in told["scenarios"]
            for r in s["routes"]
        }

    # ---- playing tests

    def play(self, tests: list[str]) -> str:
        """Play tests with the project's own command. It says what went wrong, if anything."""
        with self.playing:
            for file in dict.fromkeys(t.split("::")[0] for t in tests):
                wrong = self.run(
                    self.command(file, [t for t in tests if t.split("::")[0] == file]), len(tests)
                )
                if wrong:
                    return wrong
            self.kept.parent.mkdir(parents=True, exist_ok=True)
            self.kept.write_text(json.dumps(self.runs, ensure_ascii=False), encoding="utf-8")
            self.kept.chmod(0o600)
        return ""

    def command(self, file: str, tests: list[str]) -> list[str]:
        """The command that the project wrote down. Nothing from the page is ever part of it."""
        for language in tomllib.loads(
            (self.root / ".tellback/languages.toml").read_text(encoding="utf-8")
        ).values():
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
                self.keep(news["done"])
        clock.cancel()
        code = started.wait()
        if done:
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

    def keep(self, run: dict) -> None:
        """Keep one finished run, with a fingerprint of the code it ran."""
        files = sorted({run["test"].split("::")[0], *(c["file"] for c in run["calls"])})
        self.runs[run["test"]] = {
            **run,
            "files": files,
            "print": self.print_of(files),
            "when": time.strftime("%d %b, %H:%M:%S"),
        }

    # ---- watching

    def look(self) -> dict[str, tuple[int, int]]:
        """When each file was last written, and how long it is."""
        out = {}
        for name in git(self.root, "ls-files", "-z", "-co", "--exclude-standard").split("\0"):
            path = self.root / name
            if name and path.is_file():
                seen = path.stat()
                out[name] = (seen.st_mtime_ns, seen.st_size)
        return out

    def commit(self) -> str:
        """The commit that is checked out."""
        return git(self.root, "rev-parse", "HEAD")

    def again(self) -> str | None:
        """Read what changed, and play the tests that used it, but only if running was allowed."""
        now, head = self.look(), self.commit()
        changed = {f for f in now.keys() | self.stamps.keys() if now.get(f) != self.stamps.get(f)}
        moved, self.stamps, self.head = head != self.head, now, head
        if not changed:
            return None
        if moved:  # a pull or another branch: somebody else's code, so it waits for a new yes
            self.allowed = False
        name = min(changed).rsplit("/", 1)[-1] + (
            f" and {len(changed) - 1} more" if len(changed) > 1 else ""
        )
        try:
            before, fresh = self.ends(), Story(self.root)
        except (SyntaxError, StopIteration, KeyError, ValueError) as error:
            return f"{name} changed, but it can't be read yet: {error}"
        self.story = fresh
        used = [t for t, r in self.runs.items() if changed & set(r["files"])]
        if not used:
            return f"{name} changed. The page is up to date."
        if not self.allowed:
            return f"{name} changed. Run the tests again to see what it does."
        wrong = self.play(used)
        after = self.ends()
        other = [self.title(t) for t in used if before.get(t) != after.get(t)]
        many = f"{len(used)} test{'s' if len(used) > 1 else ''}"
        return wrong or f"{name} changed. Ran {many} again: " + (
            f"“{'”, “'.join(other)}” goes another way now."
            if other
            else "all go the same way as before."
        )

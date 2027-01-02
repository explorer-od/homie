"""Follows one checkout: reads it, plays its scenarios, and does so again when a file changes.

Recordings are kept in the user's own cache folder, never in the project.
"""

import ast
import hashlib
import json
import os
import shlex
import sys
import threading
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from tellback.data import Data
from tellback.faults import Faults
from tellback.health import Health
from tellback.links import connections
from tellback.measure import Measure
from tellback.programs import git, start
from tellback.reader import FUNCTIONS, names
from tellback.record import MARK
from tellback.story import Story

FORMAT = 5
"""Goes up when a recording holds something new, so that older ones are left alone."""
USUAL = "uv run python -m tellback open"
COMMANDS = ".tellback/languages.toml"
NONE = (
    "No test here plays a scenario yet. Begin the text of a test file with a title, and add the "
    "lines Scenario, Who, Where, Starts and Wish. tellback/README.md shows how."
)
HOME = str(Path(__file__).resolve().parents[1])
LONGEST_RUN = 1800
"""Seconds after which a run is stopped."""


def does(name: str, text: bytes) -> bytes:
    """What of a file can change a run. In Python, comments and docstrings can't."""
    if not name.endswith(".py"):
        return text
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return text
    for x in ast.walk(tree):
        if (
            isinstance(x, (ast.Module, ast.ClassDef, *FUNCTIONS))
            and ast.get_docstring(x) is not None
        ):
            x.body = x.body[1:]
    return ast.dump(tree, include_attributes=True).encode()


def version(root: Path) -> dict[str, object]:
    """The commit that a run belongs to, and whether files were changed since."""
    commit = git(root, "rev-parse", "--short", "HEAD").strip()
    return {"commit": commit, "changed": bool(git(root, "status", "--porcelain"))}


class Live:
    """One checkout: what its code says now, and what each scenario did when it last ran."""

    def __init__(self, root: Path, tell: Callable[[str, Data], None], *, name: str = "") -> None:
        origin = git(root, "remote", "get-url", "origin").strip().removesuffix(".git")
        self.root, self.tell = root, tell
        self.name = name or origin.rsplit("/", 1)[-1] or root.name
        self.playing = threading.Lock()
        self.prints: dict[tuple[Any, ...], str] = {}
        self.waiting: set[str] = set()
        self.unread = ""
        self.allowed = False
        cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "tellback"
        self.fresh: dict[str, Data] = {}
        self.kept = cache / f"{hashlib.sha256(str(root).encode()).hexdigest()[:16]}-{FORMAT}.json"
        self.runs: dict[str, Data] = (
            json.loads(self.kept.read_text(encoding="utf-8")) if self.kept.is_file() else {}
        )
        self.stamps, self.head = self.look(), self.commit()
        self.story = Story(root)
        self.measure = Measure(
            self.kept.with_name(self.kept.name.replace(".json", "-health.json")), self.print_of
        )

    # ---- what there is to show

    def known(self) -> list[str]:
        """Every test that plays a scenario, in the order of its file."""
        files = set(self.story.scenarios())
        return [t["id"] for t in self.story.tests if t["id"].split("::")[0] in files]

    def news(self) -> Data:
        """Everything the page shows, from the code now and the last run of each test."""
        known = self.known()
        self.runs = {k: v for k, v in self.runs.items() if k.split("[")[0] in known}
        order = {test: i for i, test in enumerate(known)}
        runs = [
            {**r, "old": self.old(r)}
            for r in sorted(self.runs.values(), key=lambda r: order[r["test"].split("[")[0]])
        ]
        told: Data = {
            **self.story.tell(runs),
            "name": self.name,
            "state": "Live, watching this folder",
        }
        links = connections(self.story.parts, told["inventory"])
        return {
            **told,
            "links": links,
            "health": Health(self.story.parts).tell(self.measure.true()),
        }

    def print_of(self, files: Iterable[str]) -> str:
        """A fingerprint of what these files do. New comments and new texts change nothing."""
        whole = hashlib.sha256()
        for name in files:
            whole.update(f"{name}\0{self.one(name)}\0".encode())
        return whole.hexdigest()

    def one(self, name: str) -> str:
        """The fingerprint of one file, or of the names in one folder."""
        path, stamp = self.root / name, self.stamps.get(name)
        if name.split("/", maxsplit=1)[0] == ".git":
            return ""  # a folder in one checkout and a file in another
        if path.is_dir():
            inside = (f for f in self.stamps if f.startswith(f"{name}/"))
            return "\n".join(sorted({f.removeprefix(f"{name}/").split("/")[0] for f in inside}))
        if (name, stamp) not in self.prints:
            text = path.read_bytes() if path.is_file() else b"gone"
            self.prints[name, stamp] = hashlib.sha256(does(name, text)).hexdigest()
        return self.prints[name, stamp]

    def old(self, run: Data) -> bool:
        """Whether something that this run used has changed since."""
        return run["print"] != self.print_of(run["used"])

    def ends(self) -> dict[str, tuple[Any, ...]]:
        """How each test ended, to see whether a change changed it."""
        told = self.story.tell(list(self.runs.values()))
        return {
            r["test"]: (r["result"], r["ends"], [x["code"] for x in r["steps"]])
            for s in told["scenarios"]
            for r in s["routes"]
        }

    # ---- playing tests

    def play(self, tests: list[str], said: str = "") -> str:
        """Play tests with the project's own command. It says what went wrong, if anything."""
        if not tests:
            return NONE
        with self.playing:
            self.at, self.fresh, self.stamps = version(self.root), {}, self.look()
            for end in dict.fromkeys(self.end(t) for t in tests):
                mine = [t for t in tests if self.end(t) == end]
                if wrong := self.run(self.command("record", mine), len(tests), said):
                    return wrong
            missing = set(tests) - {t.split("[")[0] for t in self.fresh}
            if missing:
                return f"These tests didn't run: {', '.join(sorted(missing))}"
            changed = self.changes()
            during = {t for t, r in self.fresh.items() if changed & set(r["used"])}
            again = {t.split("[")[0] for t in during}
            # What this run replaces goes, also a test that has another name now.
            kept = {t: r for t, r in self.runs.items() if t.split("[")[0] not in set(tests) - again}
            self.runs = kept | {t: r for t, r in self.fresh.items() if t not in during}
            self.save()
        if during:
            lost = f"so {len(during)} results don't count"
            return f"{shorter(changed)} changed while the tests ran, {lost}"
        return ""

    def save(self) -> None:
        """Keep the runs for the next time, whole or not at all."""
        self.kept.parent.mkdir(parents=True, exist_ok=True)
        draft = self.kept.with_suffix(f".{os.getpid()}")
        draft.write_text(json.dumps(self.runs, ensure_ascii=False), encoding="utf-8")
        draft.chmod(0o600)
        draft.replace(self.kept)

    def command(self, does: str, tests: list[str], *, suffix: str = "") -> list[str]:
        """The command that the project wrote down. Nothing from the page is ever part of it."""
        language = self.languages()[suffix or self.end(tests[0])]
        words = shlex.split(language[does])
        words[0] = sys.executable if words[0] == "python" else words[0]
        return [x for word in words for x in (tests if word == "{tests}" else [word])]

    @staticmethod
    def end(test: str) -> str:
        """The ending of a test's file, which tells its language."""
        return Path(test.split("::", maxsplit=1)[0]).suffix or ".py"

    def languages(self) -> dict[str, Data]:
        """What the project wrote down for each kind of file."""
        table = self.story.parts.table(".tellback/languages.toml")
        return {end: language for language in table.values() for end in language["files"]}

    # ---- measuring how well the parts are thought through

    def measure_all(self) -> str:
        """Play every test once, and note where each of them went."""
        with self.playing:
            self.stamps = self.look()
            self.measure.begin(version(self.root))
            suite = [x for language in self.languages().values() for x in language["suite"]]
            wrong = self.run(self.command("reach", suite), len(self.story.tests))
            self.measure.end()
            changed = self.changes()
        if changed and not wrong:
            return f"{shorter(changed)} changed while the tests ran. Measure again to be sure"
        return wrong

    def break_all(self, parts: list[str]) -> str:
        """Break these parts on purpose, in copies, to see whether a test notices."""
        with self.playing:
            health = Health(self.story.parts)
            self.measure.break_parts(self.root, health, parts, lambda t: self.command("test", t),
                                     lambda says: self.tell("run", {"says": says}))  # fmt: skip
        return ""

    def reach(self, tests: list[str], *, suffix: str = "") -> list[Data]:
        """Where these tests go. Nothing of it is kept."""
        kept, self.measure = self.measure, Measure(self.kept.with_suffix(".once"), self.print_of)
        with self.playing:
            self.measure.begin(version(self.root))
            self.reach_error = self.run(
                self.command("reach", tests, suffix=suffix), self.expected(tests)
            )
            runs, self.measure = self.measure.all["runs"], kept
        return runs

    def expected(self, paths: list[str]) -> int:
        """About how many tests are in these files and folders, for the progress line."""
        under = tuple(f"{p.rstrip('/')}/" for p in paths) + tuple(f"{p}::" for p in paths)
        many = sum(t["id"].startswith(under) for t in self.story.tests)
        return many or len(self.story.tests)

    def probe(self, places: list[Data]) -> None:
        """Break each of these places in a copy, and note for it which test noticed."""
        work = [p for p in places if p["tests"]]
        faults = Faults(self.root, self.story.reader.files, lambda t: self.command("test", t))
        try:
            jobs = [(p["file"], p, p["tests"], Health(self.story.parts).instead) for p in work]
            for number, found in faults.all(jobs):
                work[number]["fault"] = found
        finally:
            faults.close()

    def run(self, command: list[str], many: int, said: str = "") -> str:
        """Start one command and follow what it writes. It says what went wrong, if anything."""
        wrote: list[str] = []
        begun, done, title = time.time(), 0, ""
        here = os.pathsep.join(filter(None, [HOME, os.getenv("PYTHONPATH")]))
        env = {**os.environ, "TELLBACK_SAY": said, "PYTHONPATH": here}
        started = start(command, self.root, env)
        clock = threading.Timer(LONGEST_RUN, started.kill)
        clock.start()
        for line in started.stdout or ():
            if not line.startswith(MARK):
                wrote.append(line)
                continue
            news = json.loads(line.removeprefix(MARK))
            if "reached" in news:
                done += 1
                self.measure.add(news["reached"])
                if done % 20 == 0:
                    self.tell("run", {"says": f"Ran {done} of about {many} tests"})
            elif "started" in news:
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
        if done and code in (0, 1):  # 1: a test failed, and that is a result too
            return ""
        missing = next((x for x in wrote if "ModuleNotFoundError" in x), "").lstrip("E ").strip()
        if missing:
            return f"{missing}. Start Tellback the way the project runs its tests: {USUAL}"
        why = (
            "it took too long"
            if time.time() - begun >= LONGEST_RUN
            else (
                next((x for x in reversed(wrote) if x.strip()), "") or f"it ended with {code}"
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

    def keep(self, run: Data) -> None:
        """Keep one finished run, with a fingerprint of the code it ran."""
        self.fresh[run["test"]] = {
            **run,
            "used": self.inputs(run),
            "print": self.print_of(self.inputs(run)),
            "when": time.strftime("%d %b, %H:%M:%S"),
            **self.at,
        }

    @staticmethod
    def inputs(run: Data) -> list[str]:
        """Everything that a run depends on: what it opened, and settings that aren't there yet."""
        file = Path(run["test"].split("::")[0])
        maybe = [str(folder / "conftest.py") for folder in file.parents]
        return sorted({str(file), *run["used"], *maybe})

    # ---- watching

    def look(self) -> dict[str, tuple[int, int]]:
        """When each file was last written, and how long it is."""
        seen = {name: (self.root / name).stat() for name in names(self.root)}
        return {name: (one.st_mtime_ns, one.st_size) for name, one in seen.items()}

    def commit(self) -> str:
        """What is checked out: the commit, and the branch."""
        return git(self.root, "rev-parse", "HEAD") + git(self.root, "branch", "--show-current")

    def changes(self) -> set[str]:
        """The files that changed since the last look."""
        now, was = self.look(), self.stamps
        self.stamps = now
        return {f for f in now.keys() | was.keys() if now.get(f) != was.get(f)}

    def again(self) -> str | None:
        """Read what changed. Play the tests that used it once nothing changes any more."""
        changed, head = self.changes(), self.commit()
        # Somebody else's code, or another command to run, waits for a new yes.
        if head != self.head or COMMANDS in changed:
            self.allowed = False
        self.head = head
        if changed:
            self.waiting |= changed
            try:
                self.story, self.unread = Story(self.root), ""
            except (SyntaxError, StopIteration, KeyError, ValueError, OSError) as error:
                self.unread = f"{shorter(changed)} changed, but it can't be read yet: {error}"
            return self.unread or f"{shorter(changed)} changed."
        if not self.waiting or self.unread:
            return None
        name, self.waiting = shorter(self.waiting), set()
        used = sorted(
            {t.split("[")[0] for t, r in self.runs.items() if self.old(r)} & set(self.known())
        )
        if not used:
            return f"{name} changed. No recorded run uses it."
        if not self.allowed:
            return f"{name} changed. Run the tests again to see what it does."
        before = self.ends()
        if wrong := self.play(used):
            return wrong
        after = self.ends()
        other = sorted({self.title(t) for t in after if before.get(t) != after[t]})
        bad = sum(r["result"] != "passed" for r in self.runs.values())
        many = f"{name} changed. Ran {len(used)} test{'s' if len(used) > 1 else ''} again: "
        went = (
            f"“{'”, “'.join(other)}” goes another way now."
            if other
            else "all go the same way as before."
        )
        return many + went + (f" {bad} failed." if bad else "")


def shorter(names: set[str]) -> str:
    """The name of one file, and how many more there are."""
    more = f" and {len(names) - 1} more" if len(names) > 1 else ""
    return min(names).rsplit("/", 1)[-1] + more

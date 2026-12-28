"""Reads what a project plans to build, and what git shows was really built.

How the plans are written is the project's own choice, in .tellback/plans.toml. A task's own record
is shown beside what git says, and never takes its place.
"""

import fnmatch
import posixpath
import re
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

from tellback.data import Data, is_list
from tellback.own import settings
from tellback.reader import Reader, git

DEFAULTS = Path(__file__).with_name("plans.toml")
GROUPS = {
    "head": ("key", "value"),
    "want": ("id", "says"),
    "task": ("id", "says"),
    "field": ("key", "value"),
    "rule": (),
    "branch": ("plan", "task"),
    "merge": ("number", "plan", "task"),
    "commit": (),
}
"""The settings that are patterns, and the named groups that each needs."""


def wrong(key: str, usual: object, value: object) -> str:
    """What is wrong with one setting, or nothing."""
    if is_list(usual):
        return "" if is_list(value) else "must be a list"
    if not isinstance(value, str):
        return "must be text"
    if key not in GROUPS:
        return ""
    try:
        found = re.compile(value).groupindex
    except re.error as error:
        return f"can't be read: {error}"
    missing = [g for g in GROUPS[key] if g not in found]
    return f"needs a group called {missing[0]}" if missing else ""


def lists(root: Path) -> tuple[Data, list[str]]:
    """How this project writes its plans, and what is wrong in its own file."""
    return settings(DEFAULTS, root / ".tellback/plans.toml", wrong, {})


def flat(text: str) -> str:
    """A text that runs over several lines, as one."""
    return re.sub(r"\s+", " ", text).strip()


class Built:
    """What git shows was merged into the main branch, and what still waits on a branch."""

    def __init__(self, root: Path, how: Data) -> None:
        self.merged: dict[tuple[str, str], list[Data]] = defaultdict(list)
        self.waiting: dict[tuple[str, str], list[str]] = defaultdict(list)
        self.main: Data = {}
        self.commits: dict[str, Data] = {}
        self.named = re.compile(how["commit"])
        main = how["main"]
        now = git(root, "log", "-1", "--format=%h%x09%cs", f"{main}^{{commit}}", "--").strip()
        if not now:
            return
        commit, when = now.split("\t")
        self.main = {"name": main, "commit": commit, "when": when}
        told = git(root, "log", "--format=%H%x09%h%x09%cs%x09%s", main, "--")
        for row in told.splitlines():
            whole, commit, when, says = row.split("\t", 3)
            at = re.search(how["merge"], says)
            one = {"number": at["number"] if at else "", "commit": commit, "when": when}
            self.commits[whole] = one
            if at:
                self.merged[at["plan"], at["task"]].append(one)
        rows = git(root, "for-each-ref", f"--no-merged={main}", "--format=%(refname)",
                   "refs/heads", "refs/remotes").splitlines()  # fmt: skip
        for ref in rows:
            name = re.sub(r"^refs/(heads|remotes/[^/]+)/", "", ref)
            at = re.search(how["branch"], name)
            if at and name not in self.waiting[at["plan"], at["task"]]:
                self.waiting[at["plan"], at["task"]].append(name)

    def merges(self, key: tuple[str, str], receipt: str) -> list[Data]:
        """The merges under a task's name, and those of its receipt that really are there."""
        out = list(self.merged.get(key, []))
        for name in self.named.findall(receipt):
            found = [one for whole, one in self.commits.items() if whole.startswith(name)]
            out += [one for one in found if one not in out]
        return out

    def stage(self, key: tuple[str, str], merges: list[Data]) -> str:
        """How far a task got, as far as git can tell."""
        if not self.main:
            return "unknown"
        if merges:
            return "merged"
        return "branch" if self.waiting.get(key) else "waiting"

    def unlisted(self, plan: str, listed: set[str]) -> list[Data]:
        """Work for a plan that none of its tasks names."""
        keys = [k for k in {*self.merged, *self.waiting} if k[0] == plan and k[1] not in listed]
        return [
            {"task": k[1], "merged": self.merged.get(k, []), "branches": self.waiting.get(k, [])}
            for k in sorted(keys)
            if self.merged.get(k) or self.waiting.get(k)
        ]


def together(stages: list[str]) -> str:
    """How far several tasks got as one."""
    if not stages:
        return "unplanned"
    if len(set(stages)) == 1 and stages[0] in ("merged", "unknown", "waiting"):
        return stages[0]
    return "building"


class Plan:
    """One file that says what should be built, with the tasks beside it."""

    def __init__(self, reader: Reader, how: Data, path: str) -> None:
        self.path, self.how, self.says = path, how, how["says"]
        self.text = reader.text(path)
        top = re.match(r"---\n(.*?\n)---\n", self.text, re.DOTALL)
        rows = re.finditer(how["head"], top[1], re.MULTILINE) if top else ()
        self.head = {m["key"]: m["value"].strip() for m in rows}
        beside = posixpath.join(posixpath.dirname(path), how["work"])
        self.beside = beside if how["work"] and beside in reader.files else ""
        self.work = reader.text(self.beside) if self.beside else ""
        stem = Path(path).stem
        self.id = self.head.get(self.says["id"]) or stem
        self.title = self.head.get(self.says["title"]) or stem

    def tasks(self, built: Built, rules: set[str]) -> Iterator[Data]:
        """Each task: what its record says, and what git shows."""
        heads = list(re.finditer(self.how["task"], self.work, re.MULTILINE))
        for m, after in zip(heads, [*heads[1:], None], strict=False):
            body = self.work[m.end() : after.start() if after else None]
            rows = re.finditer(self.how["field"], body, re.MULTILINE)
            facts = {r["key"]: flat(r["value"]) for r in rows}
            names = facts.get(self.says["names"], "")
            found = list(dict.fromkeys(re.findall(self.how["rule"], names)))
            merges = built.merges((self.id, m["id"]), facts.get(self.says["receipt"], ""))
            key, state = (self.id, m["id"]), facts.get(self.says["state"], "")
            one = {"id": m["id"], "title": flat(m["says"]), "state": state, "names": names,
                   "line": self.work.count("\n", 0, m.start()) + 1,
                   "rules": [r for r in found if r in rules],
                   "unwritten": [r for r in found if r not in rules],
                   "open": [[k, facts[k]] for k in self.says["open"] if facts.get(k)],
                   "facts": {k: v for k, v in facts.items() if v},
                   "merged": merges, "branches": built.waiting.get(key, []),
                   "stage": built.stage(key, merges)}  # fmt: skip
            yield {**one, "apart": self.apart(one)}

    def apart(self, task: Data) -> str:
        """Where the record of a task and git don't agree."""
        words, said = self.how["words"], task["state"]
        done, waits = said.lower() in words["done"], said.lower() in words["waiting"]
        if task["stage"] == "merged" and not done:
            last = task["merged"][0]
            by = f"#{last['number']}" if last["number"] else last["commit"]
            return f"Merged in {by}, but its record says “{said}”"
        if task["stage"] == "branch" and waits:
            return f"It has a branch, but its record says “{said}”"
        if task["stage"] in ("branch", "waiting") and done:
            return f"Its record says “{said}”, but no merge of it was found"
        return ""

    def wants(self, tasks: list[Data]) -> Iterator[Data]:
        """Each thing that must be true afterwards, with the tasks that name it."""
        named = {t["id"]: self.named(t["names"]) for t in tasks}
        for m in re.finditer(self.how["want"], self.text, re.MULTILINE):
            by = [t for t in tasks if m["id"] in named[t["id"]]]
            yield {"id": m["id"], "says": flat(m["says"]),
                   "line": self.text.count("\n", 0, m.start()) + 1,
                   "tasks": [t["id"] for t in by],
                   "stage": together([t["stage"] for t in by])}  # fmt: skip

    @staticmethod
    def named(text: str) -> set[str]:
        """Every number that a text names, also those between two: R1 to R3."""
        found = set(re.findall(r"\b[A-Z]+\d+\w?\b", text))
        for kind, first, last in re.findall(r"\b([A-Z]+)(\d+) to \1(\d+)\b", text):
            found |= {f"{kind}{n}" for n in range(int(first), int(last) + 1)}
        return found

    def tell(self, built: Built, rules: set[str]) -> Data:
        """Everything the page shows about this plan."""
        tasks = list(self.tasks(built, rules))
        status = self.head.get(self.says["status"], "")
        stage = together([t["stage"] for t in tasks])
        if status.lower() not in self.how["words"]["approved"]:
            stage = "draft"
        elif not tasks:
            stage = "untasked"
        return {
            "id": self.id,
            "title": self.title,
            "status": status,
            "stage": stage,
            "file": self.path,
            "work": self.beside,
            "wants": list(self.wants(tasks)),
            "tasks": tasks,
            "unlisted": built.unlisted(self.id, {t["id"] for t in tasks}),
        }


def plans(reader: Reader, rules: set[str], project: Path | None = None) -> Data:
    """Every plan with what it asks for, its tasks, and what git shows of each."""
    how, bad = lists(reader.root)
    found = [f for f in reader.files if how["asks"] and fnmatch.fnmatch(f, how["asks"])]
    if not found:
        return {"plans": [], "notes": bad, "main": {}}
    built = Built(project or reader.root, how)
    if not built.main:
        says = f"git knows no branch called {how['main']}, so nobody knows what was built"
        bad.append(says)
    told = [Plan(reader, how, f).tell(built, rules) for f in found]
    return {"plans": told, "notes": bad, "main": built.main}

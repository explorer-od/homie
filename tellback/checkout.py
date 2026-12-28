"""Finds the commits of a project, copies them out, and says what changed between two."""

from pathlib import Path

from tellback.data import Data
from tellback.reader import git


def known(root: Path, name: str) -> str:
    """The commit that a name stands for. A name that git doesn't know is refused, never guessed."""
    if found := git(root, "rev-parse", "--verify", "-q", f"{name}^{{commit}}").strip():
        return found
    raise ValueError(f"There is no commit or branch called {name} here. Name one that git knows")


def copy(root: Path, commit: str, into: Path) -> Path:
    """One version of the project in a folder of its own. The project itself isn't touched."""
    git(root, "clone", "-q", "--shared", "--no-checkout", str(root), str(into))
    git(into, "checkout", "-q", "--detach", commit)
    return into


def changed_files(root: Path, base: str) -> list[Data]:
    """Each changed file: how much, and of which kind."""
    rows = git(root, "diff", "--numstat", "-M", "-z", base).split("\0")
    out: list[Data] = []
    at = 0
    while at < len(rows) and rows[at]:
        more, less, path = rows[at].split("\t")
        if not path:  # renamed: the two names follow
            path, at = rows[at + 2], at + 2
        out.append({"file": path, "more": int(more) if more.isdigit() else 0,
                    "less": int(less) if less.isdigit() else 0})  # fmt: skip
        at += 1
    new = git(root, "ls-files", "-z", "-o", "--exclude-standard").split("\0")
    out += [{"file": f, "more": len((root / f).read_text(errors="replace").splitlines()),
             "less": 0} for f in new if f]  # fmt: skip
    return out

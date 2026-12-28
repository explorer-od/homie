"""The branches that hold changes which aren't in the base yet, as git on this computer has them."""

from collections.abc import Callable
from pathlib import Path

from tellback.data import Data
from tellback.reader import git

MOST = 40
"""Branches that are looked at, the newest first."""


def names(root: Path) -> list[tuple[str, str]]:
    """Every branch here and as last fetched, the newest first. A name is listed once."""
    told = git(
        root,
        "for-each-ref",
        "--sort=-committerdate",
        "--format=%(refname)\t%(committerdate:iso8601)",
        "refs/heads",
        "refs/remotes",
    )
    out: dict[str, tuple[str, str]] = {}
    for row in told.splitlines():
        ref, when = row.split("\t")
        name = ref.removeprefix("refs/heads/").removeprefix("refs/remotes/")
        short = name.split("/", 1)[1] if ref.startswith("refs/remotes/") else name
        if short != "HEAD" and (short not in out or ref.startswith("refs/heads/")):
            out[short] = (name, when)
    return list(out.values())


def branches(root: Path, base: str, part: Callable[[str], str]) -> list[Data]:
    """Each branch with changes: how much, where, and which others change the same files."""
    if not git(root, "rev-parse", "--verify", "-q", f"{base}^{{commit}}"):
        return []
    found: list[tuple[Data, set[str]]] = []
    for name, when in names(root)[:MOST]:
        commits = int(git(root, "rev-list", "--count", f"{base}..{name}") or 0)
        files = set(git(root, "diff", "--name-only", "-z", f"{base}...{name}").split("\0")) - {""}
        if commits and files:
            one = {"name": name, "when": when[:16], "commits": commits, "files": len(files)}
            found.append(({**one, "parts": sorted({part(f) for f in files})}, files))
    return [
        {
            **one,
            "shares": [
                [other["name"], len(files & theirs)]
                for other, theirs in found
                if other is not one and files & theirs
            ],
        }
        for one, files in found
    ]

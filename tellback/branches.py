"""The branches that hold changes which aren't in the base yet, as git on this computer has them."""

from collections.abc import Callable
from pathlib import Path

from tellback.data import Data
from tellback.reader import git

MOST = 40
"""Branches that are looked into, the newest first. The others are only named."""


def names(root: Path) -> list[tuple[str, str]]:
    """Every branch here and as last fetched, the newest first.

    One that is the same here and there is listed once. Where they differ, both are.
    """
    told = git(
        root,
        "for-each-ref",
        "--sort=-committerdate",
        "--format=%(refname)\t%(committerdate:iso8601)\t%(objectname)",
        "refs/heads",
        "refs/remotes",
    )
    rows = [row.split("\t") for row in told.splitlines()]
    here = {ref.removeprefix("refs/heads/"): at for ref, _, at in rows if "refs/heads/" in ref}
    out: list[tuple[str, str]] = []
    for ref, when, at in rows:
        name = ref.removeprefix("refs/heads/").removeprefix("refs/remotes/")
        short = name.split("/", 1)[1] if ref.startswith("refs/remotes/") else name
        if short != "HEAD" and (name == short or here.get(short) != at):
            out.append((name, when))
    return out


def merged(root: Path, base: str) -> set[str]:
    """The branches that hold nothing that the base doesn't have."""
    told = git(root, "for-each-ref", f"--merged={base}", "--format=%(refname)")
    return {r.removeprefix("refs/heads/").removeprefix("refs/remotes/") for r in told.splitlines()}


def branches(root: Path, base: str, part: Callable[[str], str]) -> list[Data]:
    """Each branch with changes: how much, where, and which others change the same files."""
    if not git(root, "rev-parse", "--verify", "-q", f"{base}^{{commit}}"):
        return []
    found: list[tuple[Data, set[str]]] = []
    done = merged(root, base)
    open_ = [(name, when) for name, when in names(root) if name not in done]
    for name, when in open_[:MOST]:
        commits = int(git(root, "rev-list", "--count", f"{base}..{name}") or 0)
        files = set(git(root, "diff", "--name-only", "-z", f"{base}...{name}").split("\0")) - {""}
        one = {"name": name, "when": when[:16], "commits": commits, "files": len(files)}
        found.append(({**one, "parts": sorted({part(f) for f in files})}, files))
    unread: list[Data] = [{"name": n, "when": w[:16], "unread": True} for n, w in open_[MOST:]]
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
    ] + unread

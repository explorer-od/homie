"""Shared reading of the repository: files, folders, git."""

import ast
import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SOURCE = {".py", ".ts", ".tsx", ".js", ".c", ".h", ".cpp", ".rs", ".go"}
SKIP = {".git", ".venv", "__pycache__", "mutants", "node_modules", ".ruff_cache", ".pytest_cache"}
MAP = "tools/boundaries.json"


class GitError(Exception):
    """A git command failed."""


@dataclass(frozen=True)
class Folder:
    """What the folder map says about one folder."""

    level: str
    may_use: tuple[str, ...]
    rules: tuple[str, ...]


@dataclass(frozen=True)
class Policy:
    """The folder map and the limits for each level."""

    folders: dict[str, Folder]
    lines: dict[str, int | None]

    def owner(self, path: str) -> str | None:
        """The mapped folder a path belongs to, if any."""
        parts = path.split("/")[:-1]
        for end in range(len(parts), 0, -1):
            candidate = "/".join(parts[:end])
            if candidate in self.folders:
                return candidate
        return None


def parse_policy(text: str) -> Policy:
    """Read the folder map from its JSON text."""
    data: dict[str, Any] = json.loads(text)
    folders = {
        name: Folder(f["level"], tuple(f["may_use"]), tuple(f["rules"]))
        for name, f in data["folders"].items()
    }
    lines = {name: level["lines"] for name, level in data["levels"].items()}
    return Policy(folders, lines)


def load_policy(root: Path) -> Policy:
    """Read the folder map of a repository."""
    return parse_policy((root / MAP).read_text())


def git(root: Path, *args: str) -> str:
    """Run git in the repository and return what it prints."""
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=False)
    if done.returncode:
        raise GitError(done.stderr.strip() or f"git {args[0]} failed")
    return done.stdout


def files(root: Path) -> list[str]:
    """Every file that could be committed, so ignored folders are never examined."""
    if (root / ".git").exists():
        listed = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
        return sorted(f for f in listed.split("\0") if f and (root / f).is_file())
    found = (p.relative_to(root) for p in root.rglob("*") if p.is_file())
    return sorted(p.as_posix() for p in found if not SKIP.intersection(p.parts))


def branch(root: Path) -> str:
    """The branch being worked on, or the one a pull request runner names; empty if neither."""
    try:
        current = git(root, "branch", "--show-current").strip()
    except GitError:
        return ""
    return current or os.environ.get("GITHUB_HEAD_REF", "")


def task_of(name: str) -> str:
    """The `NNN/TNN` a branch name delivers; empty if it does not name one clearly."""
    found = re.fullmatch(r"(\d{3}/T(\d+))(?:-[^/]+)?", name)
    if not found or f"{int(found[2]):02d}" != found[2]:
        return ""
    return found[1]


def task_number(task: str) -> int:
    """The number of a task such as T12, so T100 comes after T99."""
    return int(task.removeprefix("T"))


def is_test(path: str) -> bool:
    """True for a file that holds tests."""
    return Path(path).name.startswith("test_") and path.endswith(".py")


def test_functions(source: str) -> dict[str, str]:
    """Test name (Class::name for methods) to its syntax tree, ignoring layout."""
    found: dict[str, str] = {}

    def visit(body: list[ast.stmt], prefix: str) -> None:
        for node in body:
            if isinstance(node, ast.ClassDef):
                visit(node.body, f"{prefix}{node.name}::")
            elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and re.match(
                "test_", node.name
            ):
                found[prefix + node.name] = ast.dump(node)

    visit(ast.parse(source).body, "")
    return found

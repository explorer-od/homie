"""Rules for C files: what they include, what would hide them, and what the tests ran."""

from pathlib import Path
from typing import Any

from tools.checks import repo
from tools.checks.result import Context, Finding, Result

COMPILER = "gcc"
READER = "gcov"


def sources(root: Path) -> list[str]:
    """Every C file that holds code of its own."""
    raise NotImplementedError


def includes(policy: repo.Policy, root: Path, path: str, owner: str) -> list[Finding]:
    """A C file uses only what its folder's SPEC.md lists."""
    raise NotImplementedError


def measure(root: Path, out: Path) -> dict[str, Any]:
    """What the tests ran of each C file, in the shape that coverage.py uses."""
    raise NotImplementedError


def check_native(context: Context) -> Result:
    """C files are small, hide nothing and build from what their folder may use."""
    raise NotImplementedError

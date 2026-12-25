"""Demands that wait for the task which builds the thing, listed openly in one file."""

from pathlib import Path

LIST = "tools/planned.json"


def load(root: Path) -> dict[str, str]:
    raise NotImplementedError


def waiting(root: Path, name: str) -> bool:
    raise NotImplementedError

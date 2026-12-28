"""Reads what a project plans to build, and what git shows was really built."""

from pathlib import Path

from tellback.data import Data
from tellback.reader import Reader


def lists(root: Path) -> tuple[Data, list[str]]:
    """How this project writes its plans, and what is wrong in its own file."""
    raise NotImplementedError


def plans(reader: Reader, rules: set[str]) -> Data:
    """Every plan with what it asks for, its tasks, and what git shows of each."""
    raise NotImplementedError

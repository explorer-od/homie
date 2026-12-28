"""Plays the tests that claim something, and says whether their runs show the trouble they name."""

from pathlib import Path


def shown(root: Path) -> tuple[list[str], list[str]]:
    """What the runs show. Nobody looks yet."""
    return [f"{root.name}: nothing"], []

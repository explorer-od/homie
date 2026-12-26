"""What the owner sets up from the command line: the main key and the items of a home."""

from collections.abc import Sequence
from pathlib import Path

from harness.registry.registry import Registry


def switch_on(registry: Registry, home_id: str, paths: Sequence[Path]) -> None:
    """Install and switch on for this home what the owner's settings name (REG-1)."""
    raise NotImplementedError("not implemented")

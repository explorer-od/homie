"""The branches that hold changes which aren't in the base yet, as git on this computer has them."""

from collections.abc import Callable
from pathlib import Path

from tellback.data import Data


def branches(root: Path, base: str, part: Callable[[str], str]) -> list[Data]:
    """Each branch with changes: how much, where, and which others change the same files."""
    raise NotImplementedError

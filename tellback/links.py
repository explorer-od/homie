"""Finds which part really uses which, from the imports in the code. The notes are only compared."""

from tellback.data import Data
from tellback.parts import Parts


def connections(parts: Parts, inventory: list[list[str]]) -> Data:
    """Every use of one part by another, where it stands, and what couldn't be seen."""
    raise NotImplementedError

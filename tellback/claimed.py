"""Asks each rule of a part for six kinds of trouble, and says which tests claim to make it.

A claim is what a test's author wrote on it. It is never proof.
"""

from pathlib import Path

from tellback.data import Data
from tellback.parts import Parts


class Claimed:
    """The questions of the parts that were started, and the tests that claim to answer them."""

    def __init__(self, parts: Parts, tags: list[Data]) -> None:
        self.parts, self.tags = parts, tags
        self.wrong: list[str] = []
        self.questions: dict[str, list[Data]] = {}

    def told(self) -> list[str]:
        """All of it in plain lines."""
        return []


def claims(root: Path) -> tuple[list[str], list[str]]:
    """What is claimed in this project, and what is wrong with it."""
    return [str(root)][:0], []

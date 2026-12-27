"""Reads what the page asks homie to do, and refuses what it can't be."""

from dataclasses import dataclass

PLACES = ("bathroom", "kitchen", "fridge", "nightstand", "phone")
LANGUAGES = ("en", "mr", "hi")
MOST_SAID, LONGEST = 20, 1000


@dataclass(frozen=True)
class Asked:
    """Sentences for a fresh home, in order, and the state of that home before the last one."""

    said: list[tuple[str, str, str]]
    home: str = "good"


def read(body: bytes) -> Asked:
    """The request, or a ValueError with a sentence for the page."""
    raise NotImplementedError("not implemented")

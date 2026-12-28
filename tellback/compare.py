"""Holds each walkthrough of the old code against the same one of the new code.

Nothing here is written by anyone: it only lines up two recordings and names what is not the same.
"""

from tellback.data import Data

type Lines = dict[str, set[int]]


def outline(step: Data, code: Data) -> Data:
    """The few things about one step that two versions are held against."""
    raise NotImplementedError


def align(was: list[Data], now: list[Data]) -> list[Data]:
    """Line the steps of two versions up, and name what is different in each pair."""
    raise NotImplementedError


def walks(
    ways: list[Data], old: Data, new: Data, lines: tuple[Lines, Lines], seen: Data
) -> list[Data]:
    """Every walkthrough, with what the change did to it. The ones to look at come first."""
    raise NotImplementedError

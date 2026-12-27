"""Compares what the checked-out homie did with what is expected of it."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Verdict:
    """What the comparison says about one run."""

    state: str
    why: str = ""
    step: int | None = None


def judge(before: dict, stated: list[dict], now: dict) -> Verdict:
    """passed, changed, failed, known fault or fixed, and where the run first differs."""
    raise NotImplementedError("not implemented")

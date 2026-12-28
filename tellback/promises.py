"""What a person still has to look at: changed rules, lines no test ran, and what is unknown."""

from tellback.data import Data


def rules(
    old: Data, new: Data, rows: list[Data], cases: list[Data], edited: set[str]
) -> list[Data]:
    """Every rule that was added, reworded or taken out, with the tests that show it now."""
    raise NotImplementedError


def attention(told: Data) -> list[Data]:
    """What to look at before saying yes, the most serious first."""
    raise NotImplementedError


def ledger(told: Data) -> list[Data]:
    """What this review rests on, and what it could not check."""
    raise NotImplementedError


def note(told: Data) -> str:
    """A draft of the change note, for a person to correct. Every line says where it is from."""
    raise NotImplementedError

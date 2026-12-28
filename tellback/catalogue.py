"""Says what each test rests on: the rule it is named after, and the checks that it makes."""

from tellback.data import Data
from tellback.reader import Reader


def catalogue(reader: Reader, rules: list[Data], tests: list[Data]) -> Data:
    """Every test with how it is tied to a rule and how many checks it makes."""
    raise NotImplementedError

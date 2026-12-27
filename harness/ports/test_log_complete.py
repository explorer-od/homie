"""A new kind of line can't let words in, and a new failure can be named (PRT-1, PRT-2)."""

from harness.ports import errors
from harness.ports.log import DECIMALS, EVENTS, NUMBERS, SHAPES, UNFIT, WORDS, LogLine, record_of

YES_OR_NOT = {"repeat"}  # fields that are only ever true


def test_prt1_every_field_of_every_line_says_what_it_may_hold() -> None:
    """A field with no list, shape or number of its own would be open to anything."""
    said = [*WORDS, *SHAPES, *NUMBERS, *DECIMALS, *YES_OR_NOT]
    assert len(said) == len(set(said))
    used = {name for _level, fields in EVENTS.values() for name in fields}
    assert used == set(said) - {"trace"}


def _kinds(error: type[errors.PortError]) -> set[type[errors.PortError]]:
    return {error}.union(*(_kinds(kind) for kind in error.__subclasses__()))


def test_prt2_every_failure_of_a_port_can_be_named_in_the_log() -> None:
    kinds = _kinds(errors.PortError)
    assert errors.StorageFullError in kinds
    for kind in kinds:
        told = record_of(LogLine(0.0, "ability.ended", "", {"error": kind.__name__}))
        assert told["error"] == kind.__name__ != UNFIT

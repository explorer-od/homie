"""Log port, the fixed list of what a log line may hold, and an in-memory fake (PRT-1, PRT-2).

A line holds numbers, ids and words from the lists below, never a sentence. A value that does not
fit its field is written as "?", so nothing a person said can get in through a mistake.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal, Protocol

from harness.ports.errors import PortError, PortTimeoutError

Level = Literal["info", "warn", "error"]
Value = str | int | bool
UNFIT = "?"

EVENTS: Mapping[str, tuple[Level, frozenset[str]]] = {}
WORDS: Mapping[str, frozenset[str]] = {}


@dataclass(frozen=True)
class LogLine:
    """One thing that happened. The lines of one request share a trace."""

    at_s: float
    event: str
    trace: str = ""
    fields: Mapping[str, Value] = field(default_factory=dict[str, Value])


def record_of(line: LogLine) -> dict[str, Value]:
    """The line as it is written: time, level, trace, event, then its fields."""
    raise NotImplementedError


class LogPort(Protocol):
    """Where log lines go."""

    ERRORS: tuple[type[PortError], ...] = (PortTimeoutError,)

    def write(self, line: LogLine, *, deadline_s: float) -> None:
        """Hand over one line, or raise in time and count the line as lost."""
        ...

    def flush(self, *, deadline_s: float) -> None:
        """Wait until every line handed over is where a person can read it."""
        ...


class FakeLog:
    """In-memory log for tests."""

    ERRORS: tuple[type[PortError], ...] = LogPort.ERRORS

    def __init__(self) -> None:
        self.lines: list[dict[str, Value]] = []
        self.fail_timeout = False

    def write(self, line: LogLine, *, deadline_s: float) -> None:
        """Keep the line as it would be written."""
        raise NotImplementedError

    def flush(self, *, deadline_s: float) -> None:
        """Nothing waits here; fail only when asked to."""
        raise NotImplementedError

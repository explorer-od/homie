"""Clock: the port that tells the time, and a controllable fake (PRT-1, PRT-2)."""

from typing import Protocol

from harness.ports.errors import ClockError, PortError, PortTimeoutError


class ClockPort(Protocol):
    """Time source interface."""

    ERRORS: tuple[type[PortError], ...] = (ClockError, PortTimeoutError)

    def now(self, *, deadline_s: float) -> float:
        """Return the current time in seconds; never earlier than a previous read."""
        ...


class FakeClock:
    """Controllable clock for tests."""

    ERRORS: tuple[type[PortError], ...] = ClockPort.ERRORS

    def __init__(self, current: float = 1000.0) -> None:
        self.current = current
        self.fail_timeout = False

    def advance(self, seconds: float) -> None:
        """Move the fake time forward by the given seconds."""
        self.current += seconds

    def now(self, *, deadline_s: float) -> float:
        """Return the current time in seconds; never earlier than a previous read."""
        if deadline_s <= 0 or self.fail_timeout:
            raise PortTimeoutError("clock deadline exceeded")
        return self.current

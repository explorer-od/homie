"""Clock port and fake (stub for red commit)."""

from typing import Protocol

from harness.ports.errors import ClockError, PortError, PortTimeoutError


class ClockPort(Protocol):
    """Time source interface."""

    ERRORS: tuple[type[PortError], ...] = (ClockError, PortTimeoutError)

    def now(self, *, deadline_s: float) -> float: ...


class FakeClock:
    """Controllable clock for tests (stub)."""

    ERRORS: tuple[type[PortError], ...] = ClockPort.ERRORS

    def __init__(self, current: float = 1000.0) -> None:
        self.current = current
        self.fail_timeout = False

    def advance(self, seconds: float) -> None:
        raise NotImplementedError

    def now(self, *, deadline_s: float) -> float:
        raise NotImplementedError

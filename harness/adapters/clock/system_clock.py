"""System clock adapter (stub for red commit)."""

from harness.ports.clock import ClockPort
from harness.ports.errors import PortError


class SystemClock:
    """Real wall-clock implementation of ClockPort (stub)."""

    ERRORS: tuple[type[PortError], ...] = ClockPort.ERRORS

    def now(self, *, deadline_s: float) -> float:
        raise NotImplementedError

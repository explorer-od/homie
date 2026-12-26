"""System clock adapter implementing ClockPort."""

import time

from harness.ports.clock import ClockPort
from harness.ports.errors import PortError, PortTimeoutError


class SystemClock:
    """Real wall-clock implementation of ClockPort."""

    ERRORS: tuple[type[PortError], ...] = ClockPort.ERRORS

    def now(self, *, deadline_s: float) -> float:
        """Return the wall-clock time in seconds, or time out when no time is left."""
        if deadline_s <= 0:
            raise PortTimeoutError("clock deadline exceeded")
        return time.time()

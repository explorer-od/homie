"""System clock adapter implementing ClockPort."""

import time

from harness.ports.clock import ClockPort
from harness.ports.errors import PortError, PortTimeoutError


class SystemClock:
    """Real wall-clock implementation of ClockPort."""

    ERRORS: tuple[type[PortError], ...] = ClockPort.ERRORS

    def now(self, *, deadline_s: float) -> float:
        if deadline_s <= 0:
            raise PortTimeoutError("clock deadline exceeded")
        return time.time()

"""Request log: what happened to one request, step by step, without a word anyone said (REC-5)."""

from collections.abc import Callable
from pathlib import Path

from contracts.generated.homie_answer_1 import Answer
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import ClockPort
from harness.ports.log import LogPort, Value
from harness.runner.runner import RunInput, RunResult

HAND_OVER_S = 0.01  # the longest one line may hold up a request
QUIET_S = 60.0
CODE = Path(__file__).resolve().parents[2]
SLOWED = "rate_limited"


class Trail:
    """The log lines of one request, under one trace."""

    def __init__(self, log: LogPort, clock: ClockPort, trace: str) -> None:
        del log, clock, trace

    def say(self, event: str, **fields: Value) -> None:
        """Write one line. A log that fails never stops the request."""
        raise NotImplementedError

    def ran(self, run_input: RunInput, ability_id: str, work: Callable[[], RunResult]) -> RunResult:
        """Do the work, and log how it ended and whether anything was saved."""
        raise NotImplementedError

    def crashed(self, error: BaseException) -> None:
        """Log which error it was and the line of code, never the error's own text."""
        raise NotImplementedError

    def answered(self, answer: Answer) -> Answer:
        """Log the one answer, and the time since the request arrived."""
        raise NotImplementedError


class RequestLog:
    """Starts the trail of each request, and logs what never became one."""

    def __init__(self, log: LogPort, clock: ClockPort) -> None:
        del log, clock

    def trail(self, caller: VerifiedCaller, request_id: str) -> Trail:
        """The trail of this patch's request; a repeat of the request gets the same trace.

        The trace is the start of the request's receipt, so it holds nothing the patch sent.
        """
        raise NotImplementedError

    def door_refused(self, step: str, reason: str, error: str = "") -> None:
        """Log a caller the front door turned away; a slowed-down one at most once a minute."""
        raise NotImplementedError

    def server(self, event: str) -> None:
        """Log that the server starts or stops."""
        raise NotImplementedError

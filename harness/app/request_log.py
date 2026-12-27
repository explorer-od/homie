"""Request log: what happened to one request, step by step, without a word anyone said (REC-5)."""

import secrets
import traceback
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_request_1 import Request
from harness.front_door.door import VerifiedCaller
from harness.gate.gate import GateDecision
from harness.planner.planner import PlanOutcome
from harness.ports.clock import ClockPort
from harness.ports.errors import PortError
from harness.ports.log import LogLine, LogPort, Value
from harness.runner.job_types import JobFact
from harness.runner.runner import RunInput, RunResult, receipt_for

HAND_OVER_S = 0.01  # the longest one line may hold up a request
QUIET_S = 60.0
CODE = Path(__file__).resolve().parents[2]
SLOWED = "rate_limited"


def _place(error: BaseException) -> str:
    """The innermost line of Homie's own code the error passed through."""
    frames = traceback.extract_tb(error.__traceback__)
    own = [f for f in frames if Path(f.filename).is_relative_to(CODE / "harness")]
    found = (own or frames)[-1]
    name = Path(found.filename)
    return f"{name.relative_to(CODE) if own else name.name}:{found.lineno}"


def _trace(receipt: str) -> str:
    """The start of a request's receipt, so it holds nothing the patch sent."""
    return "tr-" + receipt.removeprefix("rc-")[:12]


class Trail:
    """The log lines of one request, under one trace."""

    def __init__(self, log: LogPort, clock: ClockPort, trace: str) -> None:
        self._log = log
        self._clock = clock
        self.trace = trace
        self._now_s = 0.0
        self.began_s = self._now()

    def _now(self) -> float:
        with suppress(PortError):  # a clock that fails must not stop the request here
            self._now_s = self._clock.now(deadline_s=HAND_OVER_S)
        return self._now_s

    def _since(self, start_s: float) -> int:
        return round(1000 * (self._now() - start_s))

    def say(self, event: str, **fields: Value) -> None:
        """Write one line. A log that fails never stops the request."""
        known = {name: value for name, value in fields.items() if value != ""}
        with suppress(PortError):  # the log counts what it loses
            self._log.write(LogLine(self._now(), event, self.trace, known), deadline_s=HAND_OVER_S)

    def understood(self, plan: PlanOutcome) -> None:
        """Log what the planner made of the words."""
        self.say("request.understood", result=plan.kind, item=plan.item_id, ability=plan.ability_id)

    def decided(self, decision: GateDecision) -> None:
        """Log the gate's yes, no or ask, and its reason."""
        self.say(
            "gate.decided",
            verdict=decision.verdict,
            reason=decision.reason,
            item=decision.item_id,
            ability=decision.ability_id,
        )

    def ran(self, run_input: RunInput, ability_id: str, work: Callable[[], RunResult]) -> RunResult:
        """Do the work, and log how it ended and whether anything was saved."""
        start_s = self._now()
        result = work()
        own = receipt_for(run_input.home_id, run_input.patch_id, run_input.request_id)
        self.say(
            "ability.ended",
            item=run_input.item_id,
            ability=ability_id,
            status=result.status,
            reason=result.reason,
            error=result.error,
            saved=result.saved,
            repeat=result.repeats(own) or "",
            ms=self._since(start_s),
        )
        return result

    def crashed(self, error: BaseException) -> None:
        """Log which error it was and the line of code, never the error's own text."""
        self.say("request.crashed", error=type(error).__name__, place=_place(error))

    def answered(self, answer: Answer) -> Answer:
        """Log the one answer, and the time since the request arrived."""
        self.say("request.answered", status=answer.status, ms=self._since(self.began_s))
        return answer


class RequestLog:
    """Starts the trail of each request, and logs what never became one."""

    def __init__(self, log: LogPort, clock: ClockPort) -> None:
        self._log = log
        self._clock = clock
        self._slowed_until_s = 0.0

    def trail(self, caller: VerifiedCaller, request_id: str) -> Trail:
        """The trail of this patch's request; a repeat of the request gets the same trace."""
        receipt = receipt_for(caller.home_id, caller.patch_id, request_id)
        return Trail(self._log, self._clock, _trace(receipt))

    def job(self, fact: JobFact) -> None:
        """Log one step of a job of the engine, under the trace of its request."""
        Trail(self._log, self._clock, _trace(fact.receipt)).say(fact.event, **fact.fields)

    def arrived(self, caller: VerifiedCaller, request: Request) -> Trail:
        """Start the trail of a request, logging how long it is and never what it says."""
        trail = self.trail(caller, request.request_id)
        trail.say(
            "request.arrived",
            patch=caller.patch_id,
            kind="request",
            language=request.language.partition("-")[0],
            chars=len(request.text),
        )
        return trail

    def door_refused(self, step: str, reason: str, error: str = "") -> None:
        """Log a caller the front door turned away; a slowed-down one at most once a minute."""
        trail = Trail(self._log, self._clock, f"tr-{secrets.token_hex(6)}")
        if reason == SLOWED:
            if trail.began_s < self._slowed_until_s:
                return
            self._slowed_until_s = trail.began_s + QUIET_S
        trail.say("door.refused", step=step, reason=reason, error=error)

    def server(self, event: str) -> None:
        """Log that the server starts or stops."""
        Trail(self._log, self._clock, "").say(event)

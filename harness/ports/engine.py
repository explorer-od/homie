"""Engine port and scripted fake (PRT-1, PRT-2): chooses abilities until a job is finished."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Literal, Protocol

from harness.ports.errors import EngineError, PortError, PortTimeoutError

OutcomeStatus = Literal["done", "refused", "waiting", "failed", "uncertain"]
BurstStatus = Literal["finished", "waiting", "limit"]


@dataclass(frozen=True)
class Offer:
    """One ability the engine may ask for."""

    ability_id: str
    description: str


@dataclass(frozen=True)
class Outcome:
    """What the harness says happened when the engine asked for an ability."""

    status: OutcomeStatus
    detail: str = ""


@dataclass(frozen=True)
class PastStep:
    """A step already taken in this job, so a later burst needs nothing kept."""

    ability_id: str
    value: str
    outcome: Outcome


@dataclass(frozen=True)
class Allowance:
    """What one burst may still spend, so an engine can stop before going over (RUN-2)."""

    cost: float
    price_in_per_million: float
    price_out_per_million: float

    def output_room(self, used_in: int, used_out: int, next_in: int) -> int | None:
        """Output tokens the next turn may use; None when output is free, 0 when it must not run."""
        left = self.cost * 1_000_000 - (used_in + next_in) * self.price_in_per_million
        left -= used_out * self.price_out_per_million
        if left < 0:
            return 0
        if not self.price_out_per_million:
            return None
        return int(left // self.price_out_per_million)


def _fits(allowance: Allowance | None, rounds: int, in_tokens: int, out_tokens: int) -> bool:
    if allowance is None:
        return True
    needed = (rounds + 1) * (
        in_tokens * allowance.price_in_per_million + out_tokens * allowance.price_out_per_million
    )
    return needed <= allowance.cost * 1_000_000


@dataclass(frozen=True)
class MemoryContext:
    """Remembered talk and facts permitted for one outbound engine call (008 R1..R9)."""

    recent_talk: tuple[str, ...] = ()
    facts: tuple[str, ...] = ()


MemorySupplier = Callable[[], MemoryContext]


@dataclass(frozen=True)
class Goal:
    """Everything the engine is given for one burst."""

    text: str
    language: str
    offers: tuple[Offer, ...]
    past: tuple[PastStep, ...] = ()
    allowance: Allowance | None = None
    memory_for_call: MemorySupplier | None = None


@dataclass(frozen=True)
class BurstResult:
    """How one burst ended, and what it cost."""

    status: BurstStatus
    text: str = ""
    rounds: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    usage_unknown: bool = False


Perform = Callable[[str, str], Outcome]


class EnginePort(Protocol):
    """Chooses abilities for one goal. It can act only through ``perform``.

    A burst stops at once when ``perform`` answers ``waiting``, after ``max_rounds``
    model turns, and before a turn its ``allowance`` cannot pay for. Nothing is kept
    between bursts.
    """

    ERRORS: tuple[type[PortError], ...] = (EngineError, PortTimeoutError)

    def burst(
        self, goal: Goal, perform: Perform, *, max_rounds: int, deadline_s: float
    ) -> BurstResult:
        """Work on the goal until finished, waiting or at the limit."""
        ...


class FakeEngine:
    """Plays a written script: each turn is a list of calls, or the final words."""

    ERRORS: tuple[type[PortError], ...] = EnginePort.ERRORS

    def __init__(self) -> None:
        self.script: list[list[tuple[str, str]] | str] = []
        self.goals: list[Goal] = []
        self.call_memories: list[MemoryContext] = []
        self.fail: PortError | None = None
        # Input and output tokens each played turn uses.
        self.turn_tokens: tuple[int, int] = (0, 0)

    def burst(
        self, goal: Goal, perform: Perform, *, max_rounds: int, deadline_s: float
    ) -> BurstResult:
        """Play the next turns of the script, as a model would choose them."""
        if deadline_s <= 0:
            raise PortTimeoutError("engine deadline exceeded")
        if self.fail is not None:
            raise self.fail
        self.goals.append(goal)
        result = self._play(goal, perform, max_rounds)
        in_tokens, out_tokens = self.turn_tokens
        return replace(
            result,
            input_tokens=result.rounds * in_tokens,
            output_tokens=result.rounds * out_tokens,
        )

    def _play(self, goal: Goal, perform: Perform, max_rounds: int) -> BurstResult:
        rounds = 0
        in_tokens, out_tokens = self.turn_tokens
        while self.script:
            if rounds == max_rounds or not _fits(goal.allowance, rounds, in_tokens, out_tokens):
                return BurstResult("limit", rounds=rounds)
            if goal.memory_for_call is not None:
                self.call_memories.append(goal.memory_for_call())
            turn = self.script.pop(0)
            rounds += 1
            if isinstance(turn, str):
                return BurstResult("finished", turn, rounds)
            for ability_id, value in turn:
                if perform(ability_id, value).status == "waiting":
                    return BurstResult("waiting", rounds=rounds)
        return BurstResult("finished", rounds=rounds)

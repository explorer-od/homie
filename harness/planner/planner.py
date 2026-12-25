"""Generic phrase and model planner (stub for red commit)."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from contracts.generated.homie_item_1 import ItemAbilitiesItem, ItemAbilitiesItemPhrasesItem
from contracts.generated.homie_request_1 import Request
from harness.registry.registry import Registry

PlanKind = Literal["match", "ask", "unsupported"]


@dataclass(frozen=True)
class PlanOutcome:
    """Result of planning one patch request."""

    kind: PlanKind
    item_id: str = ""
    ability_id: str = ""
    ability: ItemAbilitiesItem | None = None
    phrase: ItemAbilitiesItemPhrasesItem | None = None
    value: str = ""
    question: str = ""


class Planner:
    """Matches known phrases from offered items, or validates model picks (stub)."""

    def __init__(self, registry: Registry, *, max_rounds: int = 6) -> None:
        self._registry = registry
        self._max_rounds = max_rounds

    def plan(
        self,
        home_id: str,
        working_parts: tuple[str, ...],
        request: Request,
        *,
        model_pick: Callable[[list[str]], str] | None = None,
        rounds: int = 1,
    ) -> PlanOutcome:
        raise NotImplementedError

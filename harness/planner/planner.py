"""Generic phrase and model planner (PLA-1..4)."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, Protocol

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem, ItemAbilitiesItemPhrasesItem
from contracts.generated.homie_request_1 import Request

PlanKind = Literal["match", "ask", "unsupported"]


class OfferedSource(Protocol):
    """Source of enabled items offered for a home and working parts."""

    def offered_on(self, home_id: str, working_parts: tuple[str, ...]) -> list[Item]: ...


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


def _phrase_matches(items: list[Item], text: str, language: str) -> list[PlanOutcome]:
    hits: list[PlanOutcome] = []
    for item in items:
        for ability in item.abilities:
            for phrase in ability.phrases:
                matched = (
                    re.fullmatch(phrase.pattern, text, re.IGNORECASE)
                    if phrase.language == language
                    else None
                )
                if matched:
                    value = matched.groupdict().get("entry", "").strip()
                    hits.append(
                        PlanOutcome(
                            kind="match",
                            item_id=item.id,
                            ability_id=ability.id,
                            ability=ability,
                            phrase=phrase,
                            value=value,
                        )
                    )
                    break
    return hits


def _from_model(
    items: list[Item], model_pick: Callable[[list[str]], str], text: str
) -> PlanOutcome:
    offered: dict[str, tuple[Item, ItemAbilitiesItem]] = {
        ability.id: (item, ability) for item in items for ability in item.abilities
    }
    chosen = model_pick(sorted(offered))
    if chosen not in offered:
        return PlanOutcome(kind="unsupported", question="I can't do that yet.")
    item, ability = offered[chosen]
    return PlanOutcome(
        kind="match",
        item_id=item.id,
        ability_id=ability.id,
        ability=ability,
        value=text,
    )


class Planner:
    """Matches known phrases from offered items, or validates model picks."""

    def __init__(self, registry: OfferedSource, *, max_rounds: int = 6) -> None:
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
        if rounds > self._max_rounds:
            return PlanOutcome(kind="unsupported", question="Stopped after maximum rounds.")
        items = self._registry.offered_on(home_id, working_parts)
        text = request.text.strip()
        hits = _phrase_matches(items, text, request.language)
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            return PlanOutcome(kind="ask", question="Which one did you mean?")
        if model_pick is not None:
            return _from_model(items, model_pick, text)
        return PlanOutcome(kind="unsupported", question="I can't do that yet.")

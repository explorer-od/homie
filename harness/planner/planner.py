"""Generic phrase and model planner (PLA-1..4)."""

import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem, ItemAbilitiesItemPhrasesItem
from contracts.generated.homie_request_1 import Request

PlanKind = Literal["match", "ask", "unsupported"]

# Replies the planner gives itself, by language tag; English when the language has none.
_REPLIES: dict[str, dict[str, str]] = json.loads(
    (Path(__file__).resolve().parent / "replies.json").read_text(encoding="utf-8")
)
# Closing punctuation and spaces: . ! ? (also full width) and the Devanagari danda.
_SENTENCE_END = re.compile(r"[\s.!?\uff1f\u0964\u0965]+$")
# A request whose closing punctuation holds a question mark asks; it never runs a change.
_QUESTION = re.compile(r"[?\uff1f]")


def _base_language(tag: str) -> str:
    """The primary subtag of a language tag, so en-IN reads as en."""
    return tag.split("-", maxsplit=1)[0].lower()


def _closeness(phrase_tag: str, request_tag: str) -> int | None:
    """How near a phrase's tag is to the request's: 0 the same tag in any case, 1 one of them
    is the other's base language, 2 two regions of one language, None another language."""
    phrase, wanted = phrase_tag.lower(), request_tag.lower()
    if phrase == wanted:
        return 0
    if _base_language(phrase) != _base_language(wanted):
        return None
    return 1 if "-" not in phrase or "-" not in wanted else 2


def _reply_table(extra: Mapping[str, Mapping[str, str]]) -> dict[str, dict[str, str]]:
    """The bundled replies with any extra ones laid over them, keyed by lower-case tag."""
    table = {tag.lower(): dict(replies) for tag, replies in _REPLIES.items()}
    for tag, replies in extra.items():
        table.setdefault(tag.lower(), {}).update(replies)
    return table


def _reply(table: dict[str, dict[str, str]], tag: str, key: str) -> str:
    """The exact tag's reply, else its base language's, else English's."""
    wanted = tag.lower()
    found = [table[t][key] for t in (wanted, _base_language(wanted)) if key in table.get(t, {})]
    return (found or [table["en"][key]])[0]


class OfferedSource(Protocol):
    """Source of enabled items offered for a home and working parts."""

    def offered_on(self, home_id: str, working_parts: tuple[str, ...]) -> list[Item]:
        """Return the enabled items the home offers on a patch with these working parts."""
        ...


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


def _phrase_matches(items: list[Item], text: str, tag: str) -> list[PlanOutcome]:
    """Matches from the phrases whose tag is closest to the request's; each ability tries its
    own phrases closest first and counts once."""
    hits: list[tuple[int, PlanOutcome]] = []
    for item in items:
        for ability in item.abilities:
            near = [
                (_closeness(phrase.language, tag), n) for n, phrase in enumerate(ability.phrases)
            ]
            for closeness, n in sorted((c, n) for c, n in near if c is not None):
                phrase = ability.phrases[n]
                matched = re.fullmatch(phrase.pattern, text, re.IGNORECASE)
                if matched:
                    value = matched.groupdict().get("entry", "").strip()
                    outcome = PlanOutcome(
                        kind="match",
                        item_id=item.id,
                        ability_id=ability.id,
                        ability=ability,
                        phrase=phrase,
                        value=value,
                    )
                    hits.append((closeness, outcome))
                    break
    closest = min((closeness for closeness, _outcome in hits), default=0)
    return [outcome for closeness, outcome in hits if closeness == closest]


def _from_model(
    items: list[Item], model_pick: Callable[[list[str]], str], text: str, unsupported: str
) -> PlanOutcome:
    offered: dict[str, tuple[Item, ItemAbilitiesItem]] = {
        ability.id: (item, ability) for item in items for ability in item.abilities
    }
    chosen = model_pick(sorted(offered))
    if chosen not in offered:
        return PlanOutcome(kind="unsupported", question=unsupported)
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

    def __init__(
        self,
        registry: OfferedSource,
        *,
        max_rounds: int = 6,
        replies: Mapping[str, Mapping[str, str]] | None = None,
    ) -> None:
        self._registry = registry
        self._replies = _reply_table(replies or {})
        self._max_rounds = max_rounds

    def _say(self, tag: str, key: str) -> str:
        return _reply(self._replies, tag, key)

    def plan(
        self,
        home_id: str,
        working_parts: tuple[str, ...],
        request: Request,
        *,
        model_pick: Callable[[list[str]], str] | None = None,
        rounds: int = 1,
    ) -> PlanOutcome:
        """Find the one thing that this sentence asks for, or say why nothing fits."""
        tag = request.language
        if rounds > self._max_rounds:
            return PlanOutcome(kind="unsupported", question=self._say(tag, "rounds"))
        items = self._registry.offered_on(home_id, working_parts)
        ending = _SENTENCE_END.search(request.text)
        text = request.text[: ending.start()] if ending else request.text
        text = text.strip()
        hits = _phrase_matches(items, text, tag)
        # Two things fit: ask which one was meant.
        if len(hits) > 1:
            return PlanOutcome(kind="ask", question=self._say(tag, "ask"))
        outcome = hits[0] if hits else None
        if outcome is None and model_pick is not None:
            outcome = _from_model(items, model_pick, text, self._say(tag, "unsupported"))
        if outcome is None:
            return PlanOutcome(kind="unsupported", question=self._say(tag, "unsupported"))
        # A question is not an order.
        if outcome.kind == "match" and ending and _QUESTION.search(ending.group()):
            return PlanOutcome(kind="ask", question=self._say(tag, "question"))
        return outcome

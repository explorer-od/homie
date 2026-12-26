"""Tests for harness/planner: what the model may pick on a patch (PLA-3) and the round limit
boundary (PLA-4)."""

from collections.abc import Callable

import pytest

from contracts.generated.homie_item_1 import (
    Item,
    ItemAbilitiesItem,
    ItemAbilitiesItemPhrasesItem,
)
from contracts.generated.homie_request_1 import Request
from harness.planner.planner import Planner


class _OfferedRegistry:
    """Offers a home's switched-on items whose parts all work on the patch."""

    def __init__(self) -> None:
        self._items: dict[str, list[Item]] = {}
        self._off: set[tuple[str, str]] = set()

    def add(self, home_id: str, item: Item) -> None:
        self._items.setdefault(home_id, []).append(item)

    def switch_off(self, home_id: str, item_id: str) -> None:
        self._off.add((home_id, item_id))

    def offered_on(self, home_id: str, working_parts: tuple[str, ...]) -> list[Item]:
        parts = set(working_parts)
        return [
            item
            for item in self._items.get(home_id, [])
            if (home_id, item.id) not in self._off and set(item.needs_parts).issubset(parts)
        ]


def _item(item_id: str, needs_parts: list[str]) -> Item:
    phrase = ItemAbilitiesItemPhrasesItem(
        language="en", pattern=r"^exact (?P<entry>.+)$", reply_done="Saved {entry}."
    )
    ability = ItemAbilitiesItem(
        id=f"{item_id}.add", action="collection.add", collection="col-1", phrases=[phrase]
    )
    return Item(
        format="homie.item/1",
        id=item_id,
        kind="skill",
        version="1.0.0",
        title=item_id,
        needs_parts=needs_parts,
        collections=["col-1"],
        abilities=[ability],
    )


def _registry() -> _OfferedRegistry:
    registry = _OfferedRegistry()
    registry.add("home-alpha", _item("demo.alpha", ["mic"]))
    registry.add("home-alpha", _item("demo.camera", ["mic", "camera"]))
    registry.add("home-alpha", _item("demo.quiet", ["mic"]))
    registry.switch_off("home-alpha", "demo.quiet")
    registry.add("home-beta", _item("demo.beta", ["mic"]))
    return registry


def _picker(chosen: str, shown: list[list[str]]) -> Callable[[list[str]], str]:
    def pick(offered: list[str]) -> str:
        shown.append(offered)
        return chosen

    return pick


@pytest.mark.parametrize(
    "not_offered",
    [
        "demo.camera.add",  # needs a part this patch lacks
        "demo.quiet.add",  # its item is switched off
        "demo.beta.add",  # another home's ability
    ],
)
def test_pla3_model_cannot_pick_an_existing_ability_not_offered_on_the_patch(
    not_offered: str,
) -> None:
    planner = Planner(_registry())
    req = Request(format="homie.request/1", request_id="r9", text="unmatched words", held=True)
    shown: list[list[str]] = []
    refused = planner.plan("home-alpha", ("mic",), req, model_pick=_picker(not_offered, shown))
    assert (refused.kind, refused.item_id, refused.ability_id, refused.value) == (
        "unsupported",
        "",
        "",
        "",
    )
    assert refused.ability is None
    assert refused.question == "I can't do that yet."
    assert shown == [["demo.alpha.add"]]


def test_pla3_an_ability_offered_once_its_part_works_can_be_picked() -> None:
    planner = Planner(_registry())
    req = Request(format="homie.request/1", request_id="r10", text="unmatched words", held=True)
    shown: list[list[str]] = []
    pick = _picker("demo.camera.add", shown)
    picked = planner.plan("home-alpha", ("mic", "camera"), req, model_pick=pick)
    assert (picked.kind, picked.item_id, picked.ability_id) == (
        "match",
        "demo.camera",
        "demo.camera.add",
    )
    assert shown == [["demo.alpha.add", "demo.camera.add"]]


def test_pla4_round_six_still_plans_and_round_seven_stops() -> None:
    planner = Planner(_registry())
    known = Request(format="homie.request/1", request_id="r11", text="exact widget", held=True)
    sixth = planner.plan("home-alpha", ("mic",), known, rounds=6)
    assert (sixth.kind, sixth.ability_id, sixth.value) == ("match", "demo.alpha.add", "widget")
    seventh = planner.plan("home-alpha", ("mic",), known, rounds=7)
    assert (seventh.kind, seventh.ability_id, seventh.value) == ("unsupported", "", "")
    assert seventh.question == "Stopped after maximum rounds."

    unknown = known.model_copy(update={"text": "unmatched words"})
    shown: list[list[str]] = []
    pick = _picker("demo.alpha.add", shown)
    modelled = planner.plan("home-alpha", ("mic",), unknown, model_pick=pick, rounds=6)
    assert (modelled.kind, modelled.ability_id) == ("match", "demo.alpha.add")
    stopped = planner.plan("home-alpha", ("mic",), unknown, model_pick=pick, rounds=7)
    assert (stopped.kind, stopped.question) == ("unsupported", "Stopped after maximum rounds.")
    assert len(shown) == 1

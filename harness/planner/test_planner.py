"""Tests for harness/planner (PLA-1 through PLA-4)."""

from contracts.generated.homie_item_1 import (
    Item,
    ItemAbilitiesItem,
    ItemAbilitiesItemPhrasesItem,
)
from contracts.generated.homie_request_1 import Request
from harness.planner.planner import Planner


class _FakeRegistry:
    def __init__(self) -> None:
        self._items: dict[str, list[Item]] = {}

    def add(self, home_id: str, item: Item) -> None:
        self._items.setdefault(home_id, []).append(item)

    def offered_on(self, home_id: str, working_parts: tuple[str, ...]) -> list[Item]:
        parts = set(working_parts)
        return [
            item for item in self._items.get(home_id, []) if set(item.needs_parts).issubset(parts)
        ]


def _item(item_id: str, pattern: str) -> Item:
    return Item(
        format="homie.item/1",
        id=item_id,
        kind="skill",
        version="1.0.0",
        title=item_id,
        needs_parts=["mic"],
        collections=["col-1"],
        abilities=[
            ItemAbilitiesItem(
                id=f"{item_id}.add",
                action="collection.add",
                collection="col-1",
                phrases=[
                    ItemAbilitiesItemPhrasesItem(
                        language="en",
                        pattern=pattern,
                        reply_done="Saved {entry}.",
                    )
                ],
            )
        ],
    )


def test_pla1_a_known_phrase_needs_no_model() -> None:
    registry = _FakeRegistry()
    registry.add("home-alpha", _item("demo.alpha", r"^record (?P<entry>.+)$"))
    planner = Planner(registry)

    req = Request(format="homie.request/1", request_id="r1", text="record widget", held=True)
    outcome = planner.plan("home-alpha", ("mic",), req)
    assert outcome.kind == "match"
    assert outcome.ability_id == "demo.alpha.add"
    assert outcome.value == "widget"

    other = planner.plan("home-beta", ("mic",), req)
    assert other.kind == "unsupported"


def test_pla2_two_equally_good_matches_lead_to_a_question() -> None:
    registry = _FakeRegistry()
    for name in ("demo.one", "demo.two"):
        registry.add("home-alpha", _item(name, r"^note (?P<entry>.+)$"))
    planner = Planner(registry)

    req = Request(format="homie.request/1", request_id="r2", text="note sample", held=True)
    outcome = planner.plan("home-alpha", ("mic",), req)
    assert outcome.kind == "ask"
    assert outcome.question


def test_pla3_model_can_only_pick_from_offered_abilities() -> None:
    registry = _FakeRegistry()
    registry.add("home-alpha", _item("demo.alpha", r"^exact (?P<entry>.+)$"))
    planner = Planner(registry)

    req = Request(format="homie.request/1", request_id="r3", text="unmatched words", held=True)
    invented = planner.plan("home-alpha", ("mic",), req, model_pick=lambda _a: "fake.ability")
    assert invented.kind == "unsupported"

    picked = planner.plan("home-alpha", ("mic",), req, model_pick=lambda _a: "demo.alpha.add")
    assert picked.kind == "match"
    assert picked.ability_id == "demo.alpha.add"


def test_pla4_stops_after_six_rounds() -> None:
    planner = Planner(_FakeRegistry())
    req = Request(format="homie.request/1", request_id="r4", text="anything", held=True)
    stopped = planner.plan("home-alpha", ("mic",), req, rounds=7)
    assert stopped.kind == "unsupported"
    assert "round" in stopped.question.lower()

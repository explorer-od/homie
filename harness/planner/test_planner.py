"""Tests for harness/planner (PLA-1 through PLA-4)."""

import pytest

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


_DONE = {
    "en": "Added {entry} to the list.",
    "hi": "{entry} सूची में जोड़ दिया.",
    "mr": "{entry} यादीत जोडले.",
}
_ADD = {
    "en": r"^(?P<entry>.+?) is over$",
    "hi": r"^(?P<entry>.+?) खत्म हो गया$",
    "mr": r"^(?P<entry>.+?) संपली$",
}


def _item_in(item_id: str, language: str, pattern: str) -> Item:
    phrase = ItemAbilitiesItemPhrasesItem(
        language=language, pattern=pattern, reply_done=_DONE[language]
    )
    ability = ItemAbilitiesItem(
        id=f"{item_id}.add", action="collection.add", collection="col-1", phrases=[phrase]
    )
    return _item(item_id, pattern).model_copy(update={"abilities": [ability]})


def _lists_planner() -> Planner:
    registry = _FakeRegistry()
    for language, pattern in _ADD.items():
        registry.add("home-alpha", _item_in(f"demo.{language}", language, pattern))
    return Planner(registry)


@pytest.mark.parametrize(
    ("language", "text", "entry"),
    [
        ("en", "Shampoo is over.", "Shampoo"),
        ("en", "Shampoo is over!", "Shampoo"),
        ("en", "  Shampoo is over . ", "Shampoo"),
        ("en", "Mr. Clean is over.", "Mr. Clean"),
        ("hi", "शैम्पू खत्म हो गया।", "शैम्पू"),
        ("hi", "शैम्पू खत्म हो गया ।", "शैम्पू"),
        ("hi", "शैम्पू खत्म हो गया॥", "शैम्पू"),
        ("hi", "शैम्पू खत्म हो गया!", "शैम्पू"),
        ("mr", "साखर संपली.", "साखर"),
        ("mr", "साखर संपली ।", "साखर"),
        ("mr", "साखर संपली॥ ", "साखर"),
    ],
)
def test_pla1_sentence_punctuation_is_ignored_and_never_stored(
    language: str, text: str, entry: str
) -> None:
    req = Request(
        format="homie.request/1", request_id="r5", text=text, held=True, language=language
    )
    outcome = _lists_planner().plan("home-alpha", ("mic",), req)
    assert outcome.kind == "match"
    assert outcome.item_id == f"demo.{language}"
    assert outcome.value == entry
    assert outcome.phrase is not None
    assert outcome.phrase.reply_done.format(entry=outcome.value) == _DONE[language].format(
        entry=entry
    )
    asked = req.model_copy(update={"text": text.rstrip(" .!\u0964\u0965") + "?"})
    question = _lists_planner().plan("home-alpha", ("mic",), asked)
    assert (question.kind, question.value, question.ability_id) == ("ask", "", "")


def test_pla1_unsupported_reply_is_in_the_request_language() -> None:
    planner = _lists_planner()
    expected = {
        "en": ("Turn on the fan.", "I can't do that yet."),
        "hi": ("पंखा चालू करो।", "यह अभी संभव नहीं है."),
        "mr": ("पंखा लाव.", "हे अजून शक्य नाही."),
        "fr": ("Allume le ventilateur.", "I can't do that yet."),
    }
    for language, (text, reply) in expected.items():
        req = Request(
            format="homie.request/1", request_id="r6", text=text, held=True, language=language
        )
        outcome = planner.plan("home-alpha", ("mic",), req)
        assert (outcome.kind, outcome.value, outcome.question) == ("unsupported", "", reply)
        invented = planner.plan("home-alpha", ("mic",), req, model_pick=lambda _a: "fake.ability")
        assert (invented.kind, invented.value, invented.question) == ("unsupported", "", reply)


def test_pla2_question_is_in_the_request_language() -> None:
    registry = _FakeRegistry()
    for name in ("demo.one", "demo.two"):
        registry.add("home-alpha", _item_in(name, "hi", _ADD["hi"]))
    req = Request(
        format="homie.request/1",
        request_id="r7",
        text="चीनी खत्म हो गया।",
        held=True,
        language="hi",
    )
    outcome = Planner(registry).plan("home-alpha", ("mic",), req)
    assert (outcome.kind, outcome.question) == ("ask", "आपका मतलब कौन सा था?")


def test_pla4_stop_message_is_in_the_request_language() -> None:
    req = Request(format="homie.request/1", request_id="r8", text="कुछ भी", held=True, language="mr")
    stopped = Planner(_FakeRegistry()).plan("home-alpha", ("mic",), req, rounds=7)
    assert (stopped.kind, stopped.question) == ("unsupported", "जास्तीत जास्त फेऱ्यांनंतर थांबवले.")

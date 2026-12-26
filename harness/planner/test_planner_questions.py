"""Tests for harness/planner: questions and regional language tags (PLA-1, PLA-2, PLA-4)."""

import pytest

from contracts.generated.homie_item_1 import (
    Item,
    ItemAbilitiesItem,
    ItemAbilitiesItemPhrasesItem,
)
from contracts.generated.homie_request_1 import Request
from harness.planner.planner import Planner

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


class _Offered:
    def __init__(self, items: list[Item]) -> None:
        self._items = items

    def offered_on(self, home_id: str, working_parts: tuple[str, ...]) -> list[Item]:
        return self._items if home_id == "home-alpha" and "mic" in working_parts else []


def _item_in(item_id: str, language: str) -> Item:
    phrase = ItemAbilitiesItemPhrasesItem(
        language=language, pattern=_ADD[language], reply_done=_DONE[language]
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
        needs_parts=["mic"],
        collections=["col-1"],
        abilities=[ability],
    )


def _lists_planner() -> Planner:
    return Planner(_Offered([_item_in(f"demo.{language}", language) for language in _ADD]))


_CONFIRM = {
    "en": "Do you want me to do that? Say it as a statement to go ahead.",
    "hi": "क्या मैं यह करूँ? करवाना हो तो बिना सवाल के कहिए.",
    "mr": "हे करू का? करायचे असल्यास प्रश्न न विचारता सांगा.",
}


def _request(text: str, language: str) -> Request:
    return Request(
        format="homie.request/1", request_id="q1", text=text, held=True, language=language
    )


@pytest.mark.parametrize(
    ("language", "statement", "question", "entry"),
    [
        ("en", "Milk is over.", "Milk is over?", "Milk"),
        ("en", "Milk is over!", "Milk is over ?", "Milk"),
        ("en", "Milk is over", "Milk is over\uff1f", "Milk"),
        ("en", "Milk is over।", "Milk is over?!", "Milk"),
        ("hi", "दूध खत्म हो गया।", "दूध खत्म हो गया?", "दूध"),
        ("hi", "दूध खत्म हो गया॥", "दूध खत्म हो गया\uff1f", "दूध"),
        ("mr", "साखर संपली.", "साखर संपली?", "साखर"),
        ("mr", "साखर संपली!", "साखर संपली ? ", "साखर"),
    ],
)
def test_pla1_a_question_asks_and_never_runs_a_change(
    language: str, statement: str, question: str, entry: str
) -> None:
    planner = _lists_planner()
    done = planner.plan("home-alpha", ("mic",), _request(statement, language))
    assert (done.kind, done.item_id, done.value) == ("match", f"demo.{language}", entry)
    assert done.phrase is not None
    assert done.phrase.reply_done.format(entry=done.value) == _DONE[language].format(entry=entry)

    asked = planner.plan("home-alpha", ("mic",), _request(question, language))
    assert (asked.kind, asked.item_id, asked.ability_id, asked.value) == ("ask", "", "", "")
    assert (asked.ability, asked.phrase, asked.question) == (None, None, _CONFIRM[language])


@pytest.mark.parametrize("language", ["en", "hi", "mr"])
def test_pla1_a_question_the_model_picks_still_asks(language: str) -> None:
    planner = _lists_planner()
    req = _request("Can you add the blue towel?", language)
    asked = planner.plan("home-alpha", ("mic",), req, model_pick=lambda _a: "demo.en.add")
    assert (asked.kind, asked.ability_id, asked.value) == ("ask", "", "")
    assert asked.question == _CONFIRM[language]


@pytest.mark.parametrize(
    ("tag", "text", "entry"),
    [
        ("en-IN", "Milk is over.", "Milk"),
        ("en-in", "Milk is over", "Milk"),
        ("hi-IN", "दूध खत्म हो गया।", "दूध"),
        ("mr-IN", "साखर संपली.", "साखर"),
    ],
)
def test_pla1_a_regional_tag_matches_like_its_base_language(
    tag: str, text: str, entry: str
) -> None:
    base = tag.split("-", maxsplit=1)[0]
    outcome = _lists_planner().plan("home-alpha", ("mic",), _request(text, tag))
    assert (outcome.kind, outcome.item_id, outcome.value) == ("match", f"demo.{base}", entry)
    assert outcome.phrase is not None
    assert outcome.phrase.language == base
    assert outcome.phrase.reply_done.format(entry=outcome.value) == _DONE[base].format(entry=entry)


@pytest.mark.parametrize("tag", ["en-IN", "hi-IN", "mr-IN"])
def test_pla1_a_regional_tag_replies_like_its_base_language(tag: str) -> None:
    base = tag.split("-", maxsplit=1)[0]
    planner = _lists_planner()
    asked = {"en": "Milk is over?", "hi": "दूध खत्म हो गया?", "mr": "साखर संपली?"}[base]
    expected = {
        "unsupported": planner.plan("home-alpha", ("mic",), _request("Turn on the fan.", base)),
        "question": planner.plan("home-alpha", ("mic",), _request(asked, base)),
        "rounds": planner.plan("home-alpha", ("mic",), _request("x", base), rounds=7),
    }
    regional = {
        "unsupported": planner.plan("home-alpha", ("mic",), _request("Turn on the fan.", tag)),
        "question": planner.plan("home-alpha", ("mic",), _request(asked, tag)),
        "rounds": planner.plan("home-alpha", ("mic",), _request("x", tag), rounds=7),
    }
    assert regional == expected
    assert base == "en" or regional["unsupported"].question != "I can't do that yet."
    assert regional["question"].question == _CONFIRM[base]


@pytest.mark.parametrize("tag", ["hi-IN", "mr-IN"])
def test_pla2_a_regional_tag_asks_which_one_in_its_base_language(tag: str) -> None:
    base = tag.split("-", maxsplit=1)[0]
    registry = _Offered([_item_in(name, base) for name in ("demo.one", "demo.two")])
    text = {"hi": "चीनी खत्म हो गया।", "mr": "साखर संपली."}[base]
    regional = Planner(registry).plan("home-alpha", ("mic",), _request(text, tag))
    plain = Planner(registry).plan("home-alpha", ("mic",), _request(text, base))
    assert (plain.kind, regional.kind) == ("ask", "ask")
    assert regional.question == plain.question

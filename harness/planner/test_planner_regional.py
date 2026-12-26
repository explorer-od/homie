"""Tests for harness/planner: phrases and replies that declare a regional tag (PLA-1, PLA-2)."""

import pytest

from contracts.generated.homie_item_1 import (
    Item,
    ItemAbilitiesItem,
    ItemAbilitiesItemPhrasesItem,
)
from contracts.generated.homie_request_1 import Request
from harness.planner.planner import Planner

_ADD = {
    "en": r"^(?P<entry>.+?) is over$",
    "hi": r"^(?P<entry>.+?) खत्म हो गया$",
    "mr": r"^(?P<entry>.+?) संपली$",
}
_SAID = {
    "en": ("Milk is over.", "Milk"),
    "hi": ("दूध खत्म हो गया।", "दूध"),
    "mr": ("साखर संपली.", "साखर"),
}
_UNKNOWN = {"en": "Turn on the fan.", "hi": "पंखा चालू करो।", "mr": "पंखा लाव."}
_CONFIRM = {
    "en": "Do you want me to do that? Say it as a statement to go ahead.",
    "hi": "क्या मैं यह करूँ? करवाना हो तो बिना सवाल के कहिए.",
    "mr": "हे करू का? करायचे असल्यास प्रश्न न विचारता सांगा.",
}
_HOMES = ("home-alpha", "home-beta")


class _Homes:
    """Offers different items in each home, like two differently configured households."""

    def __init__(self, offered: dict[str, list[Item]]) -> None:
        self._offered = offered

    def offered_on(self, home_id: str, working_parts: tuple[str, ...]) -> list[Item]:
        return self._offered.get(home_id, []) if "mic" in working_parts else []


def _item(item_id: str, tags: tuple[str, ...], pattern: str) -> Item:
    phrases = [
        ItemAbilitiesItemPhrasesItem(language=tag, pattern=pattern, reply_done=f"{tag}:{{entry}}")
        for tag in tags
    ]
    ability = ItemAbilitiesItem(
        id=f"{item_id}.add", action="collection.add", collection="col-1", phrases=phrases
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


def _request(text: str, tag: str) -> Request:
    return Request(format="homie.request/1", request_id="g1", text=text, held=True, language=tag)


def _said(planner: Planner, home_id: str, tag: str, text: str = "") -> tuple[str, str, str]:
    base = tag.split("-", maxsplit=1)[0]
    words, _entry = _SAID[base]
    outcome = planner.plan(home_id, ("mic",), _request(text or words, tag))
    said = outcome.phrase.reply_done.format(entry=outcome.value) if outcome.phrase else ""
    return (outcome.kind, outcome.item_id, said or outcome.question)


@pytest.mark.parametrize("base", ["en", "hi", "mr"])
def test_pla1_a_phrase_that_declares_a_region_matches_that_region(base: str) -> None:
    regional = f"{base}-IN"
    entry = _SAID[base][1]
    planner = Planner(
        _Homes(
            {
                "home-alpha": [_item("demo.regional", (regional,), _ADD[base])],
                "home-beta": [_item("demo.base", (base,), _ADD[base])],
            }
        )
    )
    alpha = ("match", "demo.regional", f"{regional}:{entry}")
    beta = ("match", "demo.base", f"{base}:{entry}")
    for tag in (regional, regional.lower(), f"{base}-in"):
        assert _said(planner, "home-alpha", tag) == alpha
        assert _said(planner, "home-beta", tag) == beta
    # With no closer phrase, the base language and another region fall back to it.
    for tag in (base, f"{base}-GB"):
        assert _said(planner, "home-alpha", tag) == alpha
        assert _said(planner, "home-beta", tag) == beta
    assert _said(planner, "home-gamma", regional)[0] == "unsupported"
    asked = _said(planner, "home-alpha", regional, text=_SAID[base][0].rstrip(".।") + "?")
    assert asked == ("ask", "", _CONFIRM[base])


@pytest.mark.parametrize("base", ["en", "hi", "mr"])
def test_pla1_the_closest_tag_wins_when_base_and_regional_phrases_both_match(base: str) -> None:
    regional = f"{base}-IN"
    entry = _SAID[base][1]
    planner = Planner(
        _Homes(
            {
                # One item holding both phrases, in either order.
                "home-alpha": [_item("demo.both", (base, regional), _ADD[base])],
                "home-beta": [_item("demo.both", (regional, base), _ADD[base])],
            }
        )
    )
    for home_id in _HOMES:
        assert _said(planner, home_id, regional) == ("match", "demo.both", f"{regional}:{entry}")
        assert _said(planner, home_id, f"{base}-in") == (
            "match",
            "demo.both",
            f"{regional}:{entry}",
        )
        assert _said(planner, home_id, base) == ("match", "demo.both", f"{base}:{entry}")
        assert _said(planner, home_id, f"{base}-GB") == ("match", "demo.both", f"{base}:{entry}")
    # Two items, one per tag: the closer one wins instead of asking.
    split = Planner(
        _Homes(
            {
                "home-alpha": [
                    _item("demo.base", (base,), _ADD[base]),
                    _item("demo.regional", (regional,), _ADD[base]),
                ],
                "home-beta": [
                    _item("demo.regional", (regional,), _ADD[base]),
                    _item("demo.base", (base,), _ADD[base]),
                ],
            }
        )
    )
    for home_id in _HOMES:
        assert _said(split, home_id, regional) == ("match", "demo.regional", f"{regional}:{entry}")
        assert _said(split, home_id, base) == ("match", "demo.base", f"{base}:{entry}")


@pytest.mark.parametrize("base", ["en", "hi", "mr"])
def test_pla2_two_phrases_equally_close_to_a_regional_tag_still_ask(base: str) -> None:
    regional = f"{base}-IN"
    twins = [_item(name, (regional,), _ADD[base]) for name in ("demo.one", "demo.two")]
    other = [_item(name, (f"{base}-GB",), _ADD[base]) for name in ("demo.one", "demo.two")]
    planner = Planner(_Homes({"home-alpha": twins, "home-beta": other}))
    plain = Planner(_Homes({"home-alpha": [_item(n, (base,), _ADD[base]) for n in ("a", "b")]}))
    which = _said(plain, "home-alpha", base)
    assert which[0] == "ask"
    assert _said(planner, "home-alpha", regional) == which
    assert _said(planner, "home-beta", regional) == which
    assert _said(planner, "home-alpha", base) == which


_REGIONAL_REPLIES = {
    "en-IN": {"unsupported": "Sorry, I can't do that one yet."},
    "hi-in": {"unsupported": "माफ़ कीजिए, यह अभी संभव नहीं है."},
    "MR-IN": {"unsupported": "माफ करा, हे अजून शक्य नाही."},
}


@pytest.mark.parametrize("base", ["en", "hi", "mr"])
def test_pla1_a_regional_reply_wins_over_its_base_language(base: str) -> None:
    regional = f"{base}-IN"
    local = next(v for k, v in _REGIONAL_REPLIES.items() if k.lower() == regional.lower())
    homes = _Homes({"home-alpha": [_item("demo.base", (base,), _ADD[base])]})
    tuned = Planner(homes, replies=_REGIONAL_REPLIES)
    stock = Planner(homes)
    unknown = _request(_UNKNOWN[base], regional)
    assert tuned.plan("home-alpha", ("mic",), unknown).question == local["unsupported"]
    assert tuned.plan("home-beta", ("mic",), unknown).question == local["unsupported"]
    assert stock.plan("home-alpha", ("mic",), unknown).question != local["unsupported"]
    lowered = _request(_UNKNOWN[base], regional.lower())
    assert tuned.plan("home-alpha", ("mic",), lowered).question == local["unsupported"]
    # The base language, another region and the other replies keep the base wording.
    for tag in (base, f"{base}-GB"):
        same = _request(_UNKNOWN[base], tag)
        assert tuned.plan("home-alpha", ("mic",), same) == stock.plan("home-alpha", ("mic",), same)
    asked = _request(_SAID[base][0].rstrip(".।") + "?", regional)
    assert tuned.plan("home-alpha", ("mic",), asked).question == _CONFIRM[base]
    stopped = tuned.plan("home-alpha", ("mic",), unknown, rounds=7)
    assert stopped == stock.plan("home-alpha", ("mic",), unknown, rounds=7)

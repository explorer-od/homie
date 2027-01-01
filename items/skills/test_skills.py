"""Tests for items/skills (SKL-1, SKL-2, ITM-2)."""

import re
from pathlib import Path

import pytest

from items.skills.lists.loader import load_lists_item

ALLOWED_ACTIONS = {
    "collection.add",
    "collection.list",
    "collection.undo",
    "collection.remove",
    "collection.update",
    "collection.clear",
}
REQUIRED_LANGUAGES = {"en", "mr", "hi"}


def test_skl1_lists_skill_joins_only_known_core_actions() -> None:
    item = load_lists_item()
    assert item.kind == "skill"
    assert item.abilities
    for ability in item.abilities:
        assert ability.action in ALLOWED_ACTIONS
        assert ability.collection in item.collections


def test_skl2_lists_skill_has_everyday_journey_folder() -> None:
    item = load_lists_item()
    assert item.id == "homie.lists"
    journeys = Path(__file__).resolve().parent.parent.parent / "tests" / "journeys"
    assert any(journeys.glob("test_*.py"))


def test_itm2_every_ability_has_marathi_hindi_and_english_phrases() -> None:
    item = load_lists_item()
    for ability in item.abilities:
        langs = {phrase.language for phrase in ability.phrases}
        assert REQUIRED_LANGUAGES.issubset(langs), f"{ability.id} missing languages"


def _add_phrase(language: str) -> tuple[str, str]:
    item = load_lists_item()
    add = next(ability for ability in item.abilities if ability.action == "collection.add")
    phrase = next(phrase for phrase in add.phrases if phrase.language == language)
    return phrase.pattern, phrase.reply_done


@pytest.mark.parametrize(
    ("language", "text", "entry", "reply"),
    [
        ("en", "Milk is finished", "Milk", "Added Milk to the list."),
        ("en", "Eggs are over", "Eggs", "Added Eggs to the list."),
        ("en", "Soap has run out", "Soap", "Added Soap to the list."),
        ("hi", "चीनी खत्म हो गई", "चीनी", "चीनी सूची में जोड़ दिया."),
        ("hi", "अंडे खत्म हो गए", "अंडे", "अंडे सूची में जोड़ दिया."),
        ("hi", "चीनी ख़त्म हो गई है", "चीनी", "चीनी सूची में जोड़ दिया."),
        ("hi", "दूध खतम हो गया", "दूध", "दूध सूची में जोड़ दिया."),
        ("mr", "दूध संपलं", "दूध", "दूध यादीत जोडले."),
        ("mr", "दूध संपलंय", "दूध", "दूध यादीत जोडले."),
        ("mr", "साखर संपलीय", "साखर", "साखर यादीत जोडले."),
        ("mr", "अंडी संपलेत", "अंडी", "अंडी यादीत जोडले."),
    ],
)
def test_itm2_lists_add_knows_everyday_forms_in_each_language(
    language: str, text: str, entry: str, reply: str
) -> None:
    pattern, reply_done = _add_phrase(language)
    matched = re.fullmatch(pattern, text, re.IGNORECASE)
    assert matched is not None, text
    assert matched.group("entry") == entry
    assert reply_done.format(entry=matched.group("entry")) == reply

"""Tests for items/skills (SKL-1, SKL-2, ITM-2)."""

from pathlib import Path

from items.skills.lists.loader import load_lists_item

ALLOWED_ACTIONS = {"collection.add", "collection.list", "collection.undo"}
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

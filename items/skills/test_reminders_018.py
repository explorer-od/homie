"""Tests for the portable clock, timers, reminders, and notes skill (018 R5, SKL-1, ITM-2)."""

import re

import pytest

from items.skills.reminders.loader import load_reminders_item

ALLOWED_ACTIONS = {
    "collection.add",
    "collection.list",
    "collection.undo",
    "collection.remove",
    "collection.update",
    "collection.clear",
    "clock.now",
    "clock.schedule",
    "clock.list",
    "clock.cancel",
}
REQUIRED_LANGUAGES = {"en", "mr", "hi"}
_MIN_ABILITIES = 7


def test_skl1_reminders_skill_uses_only_generic_core_actions() -> None:
    """018 R5: Clock/reminders/notes skill joins only generic core actions."""
    item = load_reminders_item()
    assert item.id == "homie.reminders"
    assert item.kind == "skill"
    assert set(item.collections) == {"notes"}
    assert len(item.abilities) >= _MIN_ABILITIES
    for ability in item.abilities:
        assert ability.action in ALLOWED_ACTIONS
        if ability.action.startswith("collection."):
            assert ability.collection in item.collections


def test_itm2_reminders_every_ability_supports_en_hi_mr() -> None:
    """ITM-2: Every clock, timer, reminder, and note ability covers EN, HI, and MR."""
    item = load_reminders_item()
    for ability in item.abilities:
        langs = {phrase.language for phrase in ability.phrases}
        assert REQUIRED_LANGUAGES.issubset(langs), f"{ability.id} missing languages"


@pytest.mark.parametrize(
    ("ability_id", "language", "text", "entry"),
    [
        ("homie.reminders.time", "en", "what time is it?", ""),
        ("homie.reminders.time", "hi", "समय क्या हुआ", ""),
        ("homie.reminders.time", "mr", "किती वाजले", ""),
        ("homie.reminders.schedule", "en", "set a timer for 10 minutes pasta", "10 minutes pasta"),
        ("homie.reminders.schedule", "en", "remind me in 5 minutes medicine", "5 minutes medicine"),
        ("homie.reminders.schedule", "hi", "10 minutes का टाइमर लगाओ", "10 minutes"),
        ("homie.reminders.schedule", "mr", "5 minutes साठी टायमर लाव", "5 minutes"),
        ("homie.notes.add", "en", "take a note gate code is 4421", "gate code is 4421"),
        ("homie.notes.add", "hi", "नोट लिखो चाबी मेज पर है", "चाबी मेज पर है"),
        ("homie.notes.add", "mr", "टीप लिहा चावी टेबलवर आहे", "चावी टेबलवर आहे"),
        ("homie.reminders.cancel", "en", "cancel timer pasta", "pasta"),
        ("homie.notes.remove", "en", "delete note gate code is 4421", "gate code is 4421"),
    ],
)
def test_itm2_reminders_and_notes_phrases_extract_entry(
    ability_id: str, language: str, text: str, entry: str
) -> None:
    """018 R5: Everyday clock, timer, reminder, and note phrases match cleanly in EN/HI/MR."""
    item = load_reminders_item()
    ability = next(a for a in item.abilities if a.id == ability_id)
    phrase = next(p for p in ability.phrases if p.language == language)
    matched = re.fullmatch(phrase.pattern, text, re.IGNORECASE)
    assert matched is not None, text
    if entry:
        assert matched.group("entry") == entry

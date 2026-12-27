"""You say something yourself.

Scenario: your-words
Order: 2
Who: you, at the bathroom patch of a home with milk on its list
Where: hardware/bathroom
Starts: Says “{text}” to the patch
Wish: see what Homie does with your own words
"""

import os

import pytest

from harness.app.scenarios.conftest import House


@pytest.fixture
def words() -> str:
    """What was typed on the page. Without a page, the usual."""
    return os.environ.get("TELLBACK_SAY") or "Shampoo is over"


@pytest.fixture
def milk(family: House) -> House:
    """Milk was put on the list in the bathroom a moment ago."""
    family.say("Milk is over", "bathroom")
    return family


def test_har3_whatever_is_said_gets_one_answer(milk: House, words: str) -> None:
    """What you type.

    Kind: typed
    Ends: The patch says “{spoken}”
    """
    language = "hi" if any("ऀ" <= letter <= "ॿ" for letter in words) else "en"
    answer = milk.say(words, "bathroom", language=language)
    assert answer.spoken or answer.shown
    assert len(milk.shopping_list()) <= len(["Milk", words])

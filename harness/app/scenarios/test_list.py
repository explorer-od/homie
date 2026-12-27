"""Somebody asks what is on the list.

Scenario: list
Title: {text}
"""

import pytest

from harness.app.scenarios.conftest import House

THINGS = ("Milk", "Soap", "Rice", "Salt")


@pytest.fixture
def full_list(family: House) -> House:
    """Four things are on the list already."""
    for thing in THINGS:
        family.say(f"{thing} is over")
    return family


def test_har3_a_screen_shows_the_whole_list(full_list: House) -> None:
    """The kitchen patch has a screen.

    Kind: works
    """
    answer = full_list.say("show list", "kitchen")
    assert (answer.status, answer.lines) == ("done", list(THINGS))


def test_har3_a_speaker_reads_the_first_three(full_list: House) -> None:
    """The bathroom patch can only speak.

    Kind: works
    """
    answer = full_list.say("show list", "bathroom")
    assert (answer.status, answer.spoken) == (
        "done",
        "Here is the list. Milk, Soap, Rice and 1 more.",
    )


def test_har3_no_words_means_no_answer_but_a_plain_no(family: House) -> None:
    """Homie doesn't know these words.

    Kind: refused
    """
    answer = family.say("sing me something", "kitchen")
    assert (answer.status, answer.spoken) == ("unsupported", "I can't do that yet.")

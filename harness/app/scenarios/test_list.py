"""Somebody asks what is on the list.

Scenario: list
Title: {text}
Who: somebody at one of the patches
Where: hardware/kitchen
Starts: Says “{text}” to the patch
Wish: know what to buy, in the way that suits the patch they stand at
"""

import pytest

from harness.app.scenarios.conftest import House
from harness.ports.errors import PortTimeoutError
from harness.ports.storage import FakeStore

THINGS = ("Milk", "Soap", "Rice", "Salt")


@pytest.fixture
def full_list(family: House) -> House:
    """Four things are on the list already."""
    for thing in THINGS:
        family.say(f"{thing} is over")
    return family


@pytest.fixture
def silent_list(pretend_disk: tuple[House, FakeStore], monkeypatch: pytest.MonkeyPatch) -> House:
    """The disk still knows the patch, but it never says what is on the list."""
    house, disk = pretend_disk

    def silent(*_: object, **__: object) -> None:
        raise PortTimeoutError("storage deadline exceeded")

    monkeypatch.setattr(disk, "list_entries", silent)
    return house


def test_har3_a_screen_shows_the_whole_list(full_list: House) -> None:
    """The kitchen patch has a screen.

    Kind: works
    Ends: The screen shows {lines}
    """
    answer = full_list.say("show list", "kitchen")
    assert (answer.status, answer.lines) == ("done", list(THINGS))


def test_har3_a_speaker_reads_the_first_three(full_list: House) -> None:
    """The bathroom patch can only speak.

    Kind: works
    Ends: The patch says “{spoken}”
    """
    answer = full_list.say("show list", "bathroom")
    assert (answer.status, answer.spoken) == (
        "done",
        "Here is the list. Milk, Soap, Rice and 1 more.",
    )


def test_har3_a_disk_that_does_not_answer_is_told(silent_list: House) -> None:
    """The disk doesn't answer in time.

    Kind: breaks
    Ends: The patch says “{spoken}”
    """
    answer = silent_list.say("show list")
    assert (answer.status, answer.spoken) == ("failed", "I couldn't read the list.")


def test_har3_no_words_means_no_answer_but_a_plain_no(family: House) -> None:
    """Homie doesn't know these words.

    Kind: refused
    Ends: The patch says “{spoken}”
    """
    answer = family.say("sing me something", "kitchen")
    assert (answer.status, answer.spoken) == ("unsupported", "I can't do that yet.")

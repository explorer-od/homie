"""Somebody takes back what they just said.

Scenario: undo
Title: {text}
Who: somebody who was wrong about the shampoo
Where: hardware/bathroom
Starts: Says “{text}” to the patch
Wish: take back their own change, and nobody else's
"""

import pytest

from harness.app.scenarios.conftest import House

LATER = 601.0


@pytest.fixture
def added(family: House) -> House:
    """Shampoo was added in the bathroom a moment ago."""
    family.say("Shampoo is over", "bathroom")
    return family


@pytest.fixture
def restarted(added: House) -> House:
    """After that, Homie was stopped and started again."""
    added.stop()
    added.start()
    return added


@pytest.fixture
def later(added: House) -> House:
    """After that, more than ten minutes went by."""
    added.clock.ahead = LATER
    return added


@pytest.fixture
def taken_back(added: House) -> House:
    """Milk was added in the kitchen, and the shampoo was taken back in the bathroom."""
    added.say("Milk is over", "kitchen")
    added.say("undo", "bathroom")
    return added


def test_rec3_undo_takes_back_the_last_change(added: House) -> None:
    """At the same patch, right away.

    Kind: works
    Ends: The patch says “{spoken}”
    """
    answer = added.say("undo", "bathroom")
    assert (answer.status, answer.spoken) == ("done", "Undone.")
    assert added.shopping_list() == []


def test_rec3_undo_at_another_patch_takes_nothing_back(added: House) -> None:
    """Somebody else says it in the kitchen.

    Kind: denied
    Ends: The patch says “{spoken}”
    """
    answer = added.say("undo", "kitchen")
    assert answer.status == "failed"
    assert added.shopping_list() == ["Shampoo"]


def test_rec3_undo_is_too_late_after_ten_minutes(later: House) -> None:
    """More than ten minutes have passed.

    Kind: denied
    Ends: The patch says “{spoken}”
    """
    answer = later.say("undo", "bathroom")
    assert answer.status == "failed"
    assert later.shopping_list() == ["Shampoo"]


def test_rec3_undo_twice_takes_back_only_once(taken_back: House) -> None:
    """They say it a second time.

    Kind: again
    Ends: The patch says “{spoken}”
    """
    answer = taken_back.say("undo", "bathroom")
    assert answer.status == "failed"
    assert taken_back.shopping_list() == ["Milk"]


def test_rvy1_undo_still_works_after_a_restart(restarted: House) -> None:
    """Homie was restarted in between.

    Kind: works
    Ends: The patch says “{spoken}”
    """
    answer = restarted.say("undo", "bathroom")
    assert answer.status == "done"
    assert restarted.shopping_list() == []

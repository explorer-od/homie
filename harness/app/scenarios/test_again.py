"""The answer got lost, so the patch sends the same message again.

Scenario: again
"""

import pytest

from harness.app.scenarios.conftest import House


@pytest.fixture
def lost(family: House) -> House:
    """The message was handled, but its answer never arrived."""
    family.say("Shampoo is over", number="b-1")
    return family


@pytest.fixture
def restarted(lost: House) -> House:
    """After that, Homie was stopped and started again."""
    lost.stop()
    lost.start()
    return lost


def test_run3_the_same_number_does_nothing_twice(lost: House) -> None:
    """Homie is still running.

    Kind: again
    """
    lost.say("Shampoo is over", number="b-1")
    assert lost.kept("shopping") == ["Shampoo"]


def test_rvy1_the_same_number_after_a_restart(restarted: House) -> None:
    """Homie was restarted in between.

    Kind: again
    """
    restarted.say("Shampoo is over", number="b-1")
    assert restarted.kept("shopping") == ["Shampoo"]

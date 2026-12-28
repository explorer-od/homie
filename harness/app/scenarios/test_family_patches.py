"""Two families use the same request number on different patches.

Scenario: family-patches
Order: 30
"""

import pytest

from harness.app.scenarios.conftest import HOME, NEXT_DOOR, House


@pytest.fixture
def neighbors(family: House) -> House:
    """A second family with its own list and screen."""
    family.switch_on("lists", NEXT_DOOR)
    family.pair("fridge", NEXT_DOOR)
    return family


@pytest.mark.proves("REC-1", kind="again")
@pytest.mark.proves("REC-1", kind="another's data")
def test_rec1_repeating_one_homes_request_keeps_both_lists_separate(neighbors: House) -> None:
    """One family repeats a request while another uses the same number.

    Kind: again
    """
    first = neighbors.say("Soap is over", number="one")
    second = neighbors.say(
        "Milk is over", "fridge", number="one", key=neighbors.keys[NEXT_DOOR, "fridge"]
    )
    repeated = neighbors.say("Soap is over", number="one")
    assert first.status == second.status == repeated.status == "done"
    assert first.receipt_id
    assert repeated.receipt_id == first.receipt_id
    assert "Soap" in first.spoken
    assert not first.shown
    assert "Milk" in second.shown
    assert not second.spoken
    assert neighbors.kept("shopping", HOME) == ["Soap"]
    assert neighbors.kept("shopping", NEXT_DOOR) == ["Milk"]

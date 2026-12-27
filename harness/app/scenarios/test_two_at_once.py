"""Two people speak in the same moment.

Scenario: together
"""

import asyncio

import pytest

from contracts.generated.homie_answer_1 import Answer
from harness.app.scenarios.conftest import HOME, NEXT_DOOR, House


def both(house: House, *said: tuple[str, str, str]) -> list[Answer]:
    """Send these messages at the same moment, each over its own line."""

    async def ask() -> list[Answer]:
        lines = (
            house.send(house.words(text, f"t-{i}"), house.keys[home, at])
            for i, (home, at, text) in enumerate(said)
        )
        return list(await asyncio.gather(*lines))

    return house.loop.run(ask())


@pytest.fixture
def next_door(family: House) -> House:
    """Another home on the same server, with a list and a bathroom patch of its own."""
    family.switch_on("lists", NEXT_DOOR)
    family.pair("bathroom", NEXT_DOOR)
    return family


def test_har3_two_patches_each_get_their_own_answer(family: House) -> None:
    """They want two different things.

    Kind: works
    """
    answers = both(family, (HOME, "bathroom", "Shampoo is over"), (HOME, "kitchen", "Milk is over"))
    assert [a.status for a in answers] == ["done", "done"]
    assert "Shampoo" in answers[0].spoken
    assert "Milk" in answers[1].shown
    assert sorted(family.kept("shopping")) == ["Milk", "Shampoo"]


def test_rec2_the_same_thing_twice_is_one_entry(family: House) -> None:
    """Both say the same.

    Kind: again
    """
    both(family, (HOME, "bathroom", "Milk is over"), (HOME, "kitchen", "Milk is over"))
    assert family.kept("shopping") == ["Milk"]


def test_rec1_two_homes_never_mix(next_door: House) -> None:
    """They live in different homes.

    Kind: works
    """
    both(
        next_door,
        (HOME, "bathroom", "Shampoo is over"),
        (NEXT_DOOR, "bathroom", "Milk is over"),
    )
    assert next_door.kept("shopping") == ["Shampoo"]
    assert next_door.kept("shopping", NEXT_DOOR) == ["Milk"]

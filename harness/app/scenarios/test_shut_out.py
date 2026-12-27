"""Somebody tries what they may not do.

Scenario: shut-out
Who: somebody at a patch in a shared room, or with a patch that was taken away
Where: hardware/bathroom
Starts: Says “{text}” to the patch
Wish: get something that is private, costs money, or isn't theirs any more
"""

import pytest
from aiohttp import WSServerHandshakeError

from contracts.generated.homie_item_1 import Item
from harness.app.scenarios.conftest import HOME, SKILLS, House


@pytest.fixture
def private_list(family: House) -> House:
    """The list belongs to one person now, and not to the whole home."""
    lists = Item.model_validate_json((SKILLS / "lists" / "item.json").read_text("utf-8"))
    own = [a.model_copy(update={"about": "person"}) for a in lists.abilities]
    family.homie.registry.install(HOME, lists.model_copy(update={"abilities": own}))
    family.homie.registry.switch_on(HOME, lists.id)
    return family


@pytest.fixture
def removed(family: House) -> House:
    """The owner took the bathroom patch out of the home."""
    door = family.homie.front_door
    door.remove(HOME, door.verify(family.keys[HOME, "bathroom"]).patch_id)
    return family


def test_gate3_private_things_are_not_told_in_a_shared_room(private_list: House) -> None:
    """The list is private.

    Kind: denied
    Ends: The patch says “{spoken}”
    """
    answer = private_list.say("show list", "bathroom")
    assert answer.status == "failed"
    assert answer.lines == []


def test_gate2_an_order_at_a_shop_is_not_known(family: House) -> None:
    """It would cost money.

    Kind: refused
    Ends: The patch says “{spoken}”
    """
    answer = family.say("order shampoo for 500 rupees", "bathroom")
    assert answer.status == "unsupported"


def test_dor2_a_patch_that_was_removed_hears_nothing(removed: House) -> None:
    """The patch was taken out of the home.

    Kind: refused
    Ends: The line is closed: “{says}”
    """
    with pytest.raises(WSServerHandshakeError, match="401"):
        removed.say("show list", "bathroom")

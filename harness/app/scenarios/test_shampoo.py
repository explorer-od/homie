"""Somebody says that something is used up.

Scenario: shampoo
Order: 1
Title: {text}
Who: somebody in the bathroom
Where: hardware/bathroom
Starts: Says “{text}” to the patch
Wish: have it on the shopping list without writing it down
"""

from http import HTTPStatus

import pytest
from aiohttp import WSServerHandshakeError

from harness.app.scenarios.conftest import HOME, House
from harness.ports.errors import PortTimeoutError
from harness.ports.storage import FakeStore, WriteOutcome


@pytest.fixture
def full_disk(pretend_disk: tuple[House, FakeStore]) -> House:
    """The home's disk has no room left."""
    house, disk = pretend_disk
    disk.fail_full = True
    return house


@pytest.fixture
def lost_reply(pretend_disk: tuple[House, FakeStore], monkeypatch: pytest.MonkeyPatch) -> House:
    """The disk saves, but its reply comes too late."""
    house, disk = pretend_disk
    save = disk.append_entry

    def saved_but_silent(*args: object, **more: object) -> WriteOutcome:
        save(*args, **more)  # type: ignore[arg-type]
        raise PortTimeoutError("storage deadline exceeded")

    monkeypatch.setattr(disk, "append_entry", saved_but_silent)
    return house


@pytest.fixture
def switched_off(house: House) -> None:
    """The lists skill was switched off in this home."""
    house.homie.registry.switch_off(HOME, "homie.lists")


@pytest.fixture
def already_sent(house: House) -> None:
    """The same message was already handled once."""
    house.say("Shampoo is over")


def test_har3_shampoo_goes_on_the_list(house: House) -> None:
    """It goes on the list.

    Kind: works
    Ends: The patch says “{spoken}”
    """
    answer = house.say("Shampoo is over")
    assert (answer.status, answer.spoken) == ("done", "Added Shampoo to the list.")
    assert house.shopping_list() == ["Shampoo"]


def test_har3_a_full_disk_is_told_and_nothing_is_saved(full_disk: House) -> None:
    """The disk is full.

    Kind: breaks
    Ends: The patch says “{spoken}”
    """
    answer = full_disk.say("Shampoo is over")
    assert (answer.status, answer.spoken) == ("failed", "I couldn't save that.")
    assert full_disk.shopping_list() == []


def test_har3_a_save_without_a_reply_is_called_uncertain(lost_reply: House) -> None:
    """It is saved, but the disk never says so.

    Kind: breaks
    Ends: The patch says “{spoken}”
    """
    answer = lost_reply.say("Shampoo is over")
    assert answer.status != "done"
    assert lost_reply.shopping_list() == ["Shampoo"]


@pytest.mark.usefixtures("switched_off")
def test_har3_a_skill_that_is_off_is_not_used(house: House) -> None:
    """The lists skill is switched off.

    Kind: refused
    Ends: The patch says “{spoken}”
    """
    answer = house.say("Shampoo is over")
    assert (answer.status, answer.spoken) == ("unsupported", "I can't do that yet.")
    assert house.shopping_list() == []


def test_har3_a_wrong_key_gets_no_further_than_the_door(house: House) -> None:
    """The patch's key is wrong.

    Kind: refused
    Ends: The line is closed: “{says}”
    """
    with pytest.raises(WSServerHandshakeError) as refused:
        house.say("Shampoo is over", key="not-a-real-key")
    assert refused.value.status == HTTPStatus.UNAUTHORIZED
    assert house.shopping_list() == []


@pytest.mark.usefixtures("already_sent")
def test_har3_the_same_message_twice_adds_one_entry(house: House) -> None:
    """The patch sends the same message again.

    Kind: again
    Ends: The patch says “{spoken}”
    """
    answer = house.say("Shampoo is over")
    assert (answer.status, answer.spoken) == ("done", "Shampoo is already on the list.")
    assert answer.receipt_id == house.heard[0].receipt_id
    assert house.shopping_list() == ["Shampoo"]

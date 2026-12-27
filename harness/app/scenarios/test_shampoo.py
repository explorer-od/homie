"""Somebody says that something is used up.

Scenario: shampoo
Order: 1
Title: {text}
"""

import resource
from collections.abc import Generator
from http import HTTPStatus

import pytest
from aiohttp import WSServerHandshakeError

from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.app.scenarios.conftest import HOME, MAIN_KEY, House


@pytest.fixture
def full_disk(house: House) -> Generator[House]:
    """The computer lets no file grow any more, as on a full disk."""
    before = resource.getrlimit(resource.RLIMIT_FSIZE)
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, before[1]))
    yield house
    resource.setrlimit(resource.RLIMIT_FSIZE, before)


@pytest.fixture
def busy_file(house: House) -> Generator[House]:
    """Another program is writing in the home's file, and doesn't finish."""
    path = SqlCipherStore(house.folder, MAIN_KEY)
    with path._write(HOME, 5.0):  # noqa: SLF001  # pyright: ignore[reportPrivateUsage]
        yield house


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
    """
    answer = house.say("Shampoo is over")
    assert (answer.status, answer.spoken) == ("done", "Added Shampoo to the list.")
    assert house.shopping_list() == ["Shampoo"]


def test_har3_a_full_disk_is_told_and_nothing_is_saved(full_disk: House) -> None:
    """The disk is full.

    Kind: breaks
    """
    answer = full_disk.say("Shampoo is over")
    assert answer.status == "failed"
    assert full_disk.shopping_list() == []


def test_har3_a_file_that_is_in_use_is_told_and_nothing_is_saved(busy_file: House) -> None:
    """Another program holds the file.

    Kind: breaks
    """
    answer = busy_file.say("Shampoo is over")
    assert answer.status == "failed"
    assert busy_file.shopping_list() == []


@pytest.mark.usefixtures("switched_off")
def test_har3_a_skill_that_is_off_is_not_used(house: House) -> None:
    """The lists skill is switched off.

    Kind: refused
    """
    answer = house.say("Shampoo is over")
    assert (answer.status, answer.spoken) == ("unsupported", "I can't do that yet.")
    assert house.shopping_list() == []


def test_har3_a_wrong_key_gets_no_further_than_the_door(house: House) -> None:
    """The patch's key is wrong.

    Kind: refused
    """
    with pytest.raises(WSServerHandshakeError) as refused:
        house.say("Shampoo is over", key="not-a-real-key")
    assert refused.value.status == HTTPStatus.UNAUTHORIZED
    assert house.shopping_list() == []


@pytest.mark.usefixtures("already_sent")
def test_har3_the_same_message_twice_adds_one_entry(house: House) -> None:
    """The patch sends the same message again.

    Kind: again
    """
    answer = house.say("Shampoo is over")
    assert (answer.status, answer.spoken) == ("done", "Shampoo is already on the list.")
    assert answer.receipt_id == house.heard[0].receipt_id
    assert house.shopping_list() == ["Shampoo"]

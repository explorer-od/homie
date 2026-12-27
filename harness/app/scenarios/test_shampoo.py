"""Somebody says that something is used up.

Scenario: shampoo
Order: 1
Title: {text}
"""

import resource
import subprocess
import sys
from collections.abc import Generator
from contextlib import contextmanager
from http import HTTPStatus

import pytest
from aiohttp import WSServerHandshakeError

from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.app.scenarios.conftest import HOME, MAIN_KEY, House

HOLDER = """
import fcntl, sys, time
with open(sys.argv[1], "r+b") as file:
    fcntl.lockf(file, fcntl.LOCK_EX, 512, 0x40000000)
    print("holding", flush=True)
    time.sleep(60)
"""
"""Locks a file of SQLite as every program does that wants it for itself."""


@contextmanager
def no_room() -> Generator[None]:
    """The computer lets no file grow any more, as on a full disk."""
    before = resource.getrlimit(resource.RLIMIT_FSIZE)
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, before[1]))
    try:
        yield
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, before)


@contextmanager
def in_use(house: House) -> Generator[None]:
    """Another program has the home's file to itself, and doesn't finish."""
    file = SqlCipherStore(house.folder, MAIN_KEY).db_path(HOME)
    other = subprocess.Popen([sys.executable, "-c", HOLDER, str(file)], stdout=subprocess.PIPE)
    assert other.stdout
    assert other.stdout.readline() == b"holding\n"
    try:
        yield
    finally:
        other.kill()
        other.communicate()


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
    assert house.kept("shopping") == ["Shampoo"]


def test_har3_a_full_disk_is_told_and_nothing_is_saved(house: House) -> None:
    """The disk is full.

    Kind: breaks
    """
    with no_room():
        answer = house.say("Shampoo is over")
    assert answer.status == "failed"
    assert house.kept("shopping") == []


def test_har3_a_file_that_is_in_use_is_told_and_nothing_is_saved(house: House) -> None:
    """Another program holds the file.

    Kind: breaks
    """
    with in_use(house), pytest.raises(WSServerHandshakeError) as refused:
        house.say("Shampoo is over")
    assert refused.value.status == HTTPStatus.SERVICE_UNAVAILABLE
    assert house.kept("shopping") == []


@pytest.mark.usefixtures("switched_off")
def test_har3_a_skill_that_is_off_is_not_used(house: House) -> None:
    """The lists skill is switched off.

    Kind: refused
    """
    answer = house.say("Shampoo is over")
    assert (answer.status, answer.spoken) == ("unsupported", "I can't do that yet.")
    assert house.kept("shopping") == []


def test_har3_a_wrong_key_gets_no_further_than_the_door(house: House) -> None:
    """The patch's key is wrong.

    Kind: refused
    """
    with pytest.raises(WSServerHandshakeError) as refused:
        house.say("Shampoo is over", key="not-a-real-key")
    assert refused.value.status == HTTPStatus.UNAUTHORIZED
    assert house.kept("shopping") == []


@pytest.mark.usefixtures("already_sent")
def test_har3_the_same_message_twice_adds_one_entry(house: House) -> None:
    """The patch sends the same message again.

    Kind: again
    """
    answer = house.say("Shampoo is over")
    assert (answer.status, answer.spoken) == ("done", "Shampoo is already on the list.")
    assert answer.receipt_id == house.heard[0].receipt_id
    assert house.kept("shopping") == ["Shampoo"]

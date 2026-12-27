"""Somebody sets up a new patch.

Scenario: new-patch
Who: the owner, with a new patch and a code from Homie
Where: hardware
Starts: Types the code “{code}” on the {label} patch
Wish: have the patch belong to this home, and to no other
"""

from http import HTTPStatus

import pytest
from aiohttp import ClientSession

from harness.app.scenarios.conftest import HOME, House

SLOWED_AFTER = 5


def send(house: House, code: str) -> tuple[int, dict[str, str]]:
    """What a new patch sends once, and what comes back."""

    async def ask() -> tuple[int, dict[str, str]]:
        words = {"format": "homie.pair/1", "code": code, "label": "nightstand",
                 "parts": ["mic", "speaker"]}  # fmt: skip
        async with (
            ClientSession() as patch,
            patch.post(house.server.make_url("/pair"), json=words) as reply,
        ):
            return reply.status, await reply.json()

    return house.loop.run(ask())


@pytest.fixture
def code(family: House) -> str:
    """The owner asked Homie for a code."""
    return family.homie.front_door.issue_code(HOME)


@pytest.fixture
def used(family: House, code: str) -> str:
    """The code has already paired another patch."""
    send(family, code)
    return code


def test_dor4_the_right_code_gives_the_patch_its_own_key(family: House, code: str) -> None:
    """The code is right.

    Kind: works
    Ends: With its new key, the patch hears “{spoken}”
    """
    status, reply = send(family, code)
    assert status == HTTPStatus.OK
    assert family.say("Shampoo is over", key=reply["token"]).status == "done"


def test_dor4_a_code_works_only_once(family: House, used: str) -> None:
    """The code was used before.

    Kind: refused
    Ends: The patch gets no key: “{says}”
    """
    status, _ = send(family, used)
    assert status == HTTPStatus.UNAUTHORIZED


def test_dor4_a_wrong_code_is_refused(family: House) -> None:
    """The code is wrong.

    Kind: refused
    Ends: The patch gets no key: “{says}”
    """
    status, _ = send(family, "WRONG-01")
    assert status == HTTPStatus.UNAUTHORIZED


@pytest.fixture
def guesser(family: House) -> None:
    """Somebody has already tried many wrong codes."""
    for number in range(SLOWED_AFTER):
        send(family, f"WRONG-{number:02}")


@pytest.mark.usefixtures("guesser")
def test_dor5_somebody_who_guesses_has_to_wait(family: House, code: str) -> None:
    """After too many wrong codes, even the right one has to wait.

    Kind: refused
    Ends: The patch gets no key: “{says}”
    """
    status, _ = send(family, code)
    assert status == HTTPStatus.TOO_MANY_REQUESTS

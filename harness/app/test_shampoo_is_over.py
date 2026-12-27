"""Somebody says that something is used up.

Scenario: shampoo
Title: {text}
Who: somebody in the bathroom
Where: hardware/bathroom
Starts: Says “{text}” to the patch
Wish: have it on the shopping list without writing it down
"""

import asyncio
import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http import HTTPStatus
from pathlib import Path

import pytest
from aiohttp import ClientSession, WSServerHandshakeError
from aiohttp.test_utils import TestServer

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.ports.clock import FakeClock
from harness.ports.errors import PortTimeoutError
from harness.ports.storage import FakeStore, WriteOutcome

LISTS = Path(__file__).parents[2] / "items/skills/lists/item.json"
HOME = "home-alpha"
MAIN_KEY = "a-key-for-tests-only"
MORNING = 1798342200.0
BATHROOM = {
    "format": "homie.pair/1",
    "label": "bathroom",
    "parts": ["mic", "speaker", "light"],
}


@dataclass
class House:
    """A home with the lists skill and one paired bathroom patch."""

    homie: HomieRuntime
    folder: Path
    disk: FakeStore | None
    key: str
    server: TestServer
    loop: asyncio.Runner
    heard: list[Answer] = field(default_factory=list)

    def say(self, text: str, number: str = "b-1", key: str = "") -> Answer:
        """Send what was said over a real connection, as the patch does, and wait for the answer."""
        words = {"format": "homie.request/1", "request_id": number, "text": text, "held": True}
        answer = Answer.model_validate_json(self.loop.run(self._send(words, key or self.key)))
        self.heard.append(answer)
        return answer

    async def _send(self, words: dict[str, object], key: str) -> str:
        """One message to the real web server, and what comes back."""
        header = {"Authorization": f"Bearer {key}"}
        async with (
            ClientSession() as patch,
            patch.ws_connect(self.server.make_url("/ws"), headers=header) as line,
        ):
            await line.send_str(json.dumps(words))
            return str(await line.receive_str())

    def shopping_list(self) -> list[str]:
        """What stands on the list. A real disk is opened anew, as after a restart."""
        disk = self.disk or SqlCipherStore(self.folder, MAIN_KEY)
        return [entry.value for entry in disk.list_entries(HOME, "shopping", deadline_s=2.0)]


@contextmanager
def _house(folder: Path, disk: FakeStore | None) -> Iterator[House]:
    """A running home with the lists skill on and a paired bathroom patch."""
    clock = FakeClock(MORNING) if disk else None
    homie = HomieRuntime(Settings("127.0.0.1", 0, folder, MAIN_KEY), store=disk, clock=clock)
    code = homie.front_door.issue_code(HOME)
    paired = homie.front_door.pair(Pair.model_validate({**BATHROOM, "code": code}))
    homie.registry.install(HOME, Item.model_validate(json.loads(LISTS.read_text("utf-8"))))
    homie.registry.switch_on(HOME, "homie.lists")
    server = TestServer(homie.web_app())
    with asyncio.Runner() as loop:
        loop.run(server.start_server())
        yield House(homie, folder, disk, paired.token, server, loop)
        loop.run(server.close())


@pytest.fixture(params=["real", "pretend"])
def house(tmp_path: Path, request: pytest.FixtureRequest) -> Iterator[House]:
    """A home with the lists skill on and a paired bathroom patch, with a real or a pretend disk."""
    with _house(tmp_path, None if request.param == "real" else FakeStore()) as house:
        yield house


@pytest.fixture
def pretend_disk(tmp_path: Path) -> Iterator[tuple[House, FakeStore]]:
    """The same home with a pretend disk, which can be told to fail."""
    disk = FakeStore()
    with _house(tmp_path, disk) as house:
        yield house, disk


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

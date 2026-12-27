"""Shampoo is over.

Scenario: shampoo
Who: somebody in the bathroom
Where: hardware/bathroom
Starts: Says “{text}” to the patch
Wish: have it on the shopping list without writing it down
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from harness.adapters.web import http_server
from harness.adapters.web.http_server import HttpAuthError, WebCallbacks
from harness.app import runtime
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.ports.clock import FakeClock
from harness.ports.errors import PortTimeoutError
from harness.ports.storage import FakeStore, WriteOutcome

LISTS = Path(__file__).parents[2] / "items/skills/lists/item.json"
HOME = "home-alpha"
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
    store: FakeStore
    door: WebCallbacks
    key: str
    heard: list[Answer] = field(default_factory=list)

    def say(self, text: str, number: str = "b-1") -> Answer:
        """Send what was said, as the patch's open line does, and wait for the answer."""
        words = {"format": "homie.request/1", "request_id": number, "text": text, "held": True}
        caller = self.door.verify(self.key, "10.0.0.5")
        message = json.dumps(words)
        caller, answers = http_server._dispatch_text(self.door, caller, message)  # noqa: SLF001
        answer = answers[-1]
        assert isinstance(answer, Answer)
        self.heard.append(answer)
        return answer

    def shopping_list(self) -> list[str]:
        """What stands on the list."""
        return [entry.value for entry in self.homie.records.read(HOME, "shopping")]


@pytest.fixture
def house(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> House:
    """A home with the lists skill on and a paired bathroom patch."""
    monkeypatch.setattr(runtime, "build_web_app", lambda callbacks: callbacks)
    store = FakeStore()
    homie = HomieRuntime(
        Settings("127.0.0.1", 8080, tmp_path, "a-key-for-tests"),
        store=store,
        clock=FakeClock(MORNING),
    )
    door: WebCallbacks = homie.web_app()  # type: ignore[assignment]
    code = homie.front_door.issue_code(HOME)
    _patch, key = door.pair(Pair.model_validate({**BATHROOM, "code": code}), "10.0.0.5")
    homie.registry.install(HOME, Item.model_validate(json.loads(LISTS.read_text("utf-8"))))
    homie.registry.switch_on(HOME, "homie.lists")
    return House(homie, store, door, key)


@pytest.fixture
def full_disk(house: House) -> None:
    """The home's disk has no room left."""
    house.store.fail_full = True


@pytest.fixture
def lost_reply(house: House, monkeypatch: pytest.MonkeyPatch) -> None:
    """The disk saves, but its reply comes too late."""
    save = house.store.append_entry

    def saved_but_silent(*args: object, **more: object) -> WriteOutcome:
        save(*args, **more)  # type: ignore[arg-type]
        raise PortTimeoutError("storage deadline exceeded")

    monkeypatch.setattr(house.store, "append_entry", saved_but_silent)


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


@pytest.mark.usefixtures("full_disk")
def test_har3_a_full_disk_is_told_and_nothing_is_saved(house: House) -> None:
    """The disk is full.

    Kind: breaks
    Ends: The patch says “{spoken}”
    """
    answer = house.say("Shampoo is over")
    assert answer.status == "failed"
    assert answer.spoken == "I couldn't save that."
    assert house.shopping_list() == []


@pytest.mark.usefixtures("lost_reply")
def test_har3_a_save_without_a_reply_is_called_uncertain(house: House) -> None:
    """It is saved, but the disk never says so.

    Kind: breaks
    Ends: The patch says “{spoken}”
    """
    answer = house.say("Shampoo is over")
    assert answer.status == "failed"
    assert answer.spoken == "I'm not sure that happened. Please check before asking again."
    assert house.shopping_list() == ["Shampoo"]


@pytest.mark.usefixtures("switched_off")
def test_har3_a_skill_that_is_off_is_not_used(house: House) -> None:
    """The lists skill is switched off.

    Kind: refused
    Ends: The patch says “{spoken}”
    """
    answer = house.say("Shampoo is over")
    assert answer.status == "unsupported"
    assert answer.spoken == "I can't do that yet."
    assert house.shopping_list() == []


def test_har3_a_wrong_key_gets_no_further_than_the_door(house: House) -> None:
    """The patch's key is wrong.

    Kind: refused
    Ends: The line is closed: “{says}”
    """
    with pytest.raises(HttpAuthError) as refused:
        house.door.verify("not-a-real-key", "10.0.0.5")
    assert refused.value.code == "unauthorized"
    assert house.heard == []


@pytest.mark.usefixtures("already_sent")
def test_har3_the_same_message_twice_adds_one_entry(house: House) -> None:
    """The patch sends the same message again.

    Kind: again
    Ends: The patch says “{spoken}”
    """
    answer = house.say("Shampoo is over")
    assert answer.status == "done"
    assert answer.spoken == "Shampoo is already on the list."
    assert answer.receipt_id and answer.receipt_id == house.heard[0].receipt_id
    assert house.shopping_list() == ["Shampoo"]

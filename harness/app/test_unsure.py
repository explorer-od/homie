"""Tests for harness/app: Homie says so when it can't know whether a save was made (HAR-3)."""

import json
from pathlib import Path

import pytest

from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_request_1 import Request
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.errors import PortTimeoutError
from harness.ports.storage import AppendRequest, FakeStore, StoredEntry, WriteOutcome

LISTS = Path(__file__).resolve().parents[2] / "items" / "skills" / "lists" / "item.json"
SAID = {
    "home-a": ("en", "Shampoo is over"),
    "home-b": ("hi", "शैम्पू ख़त्म हो गया"),
    "home-c": ("mr", "शॅम्पू संपले"),
}
UNSURE = {
    "en": "I'm not sure that happened. Please check before asking again.",
    "hi": "पक्का नहीं कि यह हुआ. दोबारा कहने से पहले जाँच लें.",
    "mr": "हे झाले की नाही नक्की नाही. पुन्हा सांगण्याआधी तपासा.",
}


class _SilentStore(FakeStore):
    """Its reply to a save or a read comes too late, whether or not the save was made."""

    saves = True

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        if self.saves:
            super().append_entry(home_id, request, deadline_s=deadline_s)
        raise PortTimeoutError("the reply came too late")


class _SilentReads(FakeStore):
    silent = False

    def list_entries(
        self, home_id: str, collection: str, *, deadline_s: float
    ) -> list[StoredEntry]:
        if self.silent:
            raise PortTimeoutError("the reply came too late")
        return super().list_entries(home_id, collection, deadline_s=deadline_s)


def _say(tmp_path: Path, store: FakeStore, home: str, text: str, language: str) -> tuple[str, str]:
    runtime = HomieRuntime(
        Settings("127.0.0.1", 0, tmp_path, "secret-key-for-tests"),
        store=store,
        clock=FakeClock(100.0),
    )
    runtime.registry.install(home, Item.model_validate(json.loads(LISTS.read_text("utf-8"))))
    runtime.registry.switch_on(home, "homie.lists")
    if isinstance(store, _SilentReads):
        store.silent = True
    caller = VerifiedCaller(home, "p1", "bathroom", ("mic", "speaker", "screen"))
    request = Request(
        format="homie.request/1", request_id="r1", text=text, held=True, language=language
    )
    answer = runtime.handle_request(caller, request)
    return answer.status, answer.spoken


@pytest.mark.parametrize("saves", [True, False])
@pytest.mark.parametrize("home", sorted(SAID))
def test_har3_a_save_that_nobody_confirmed_is_called_unsure(
    tmp_path: Path, home: str, *, saves: bool
) -> None:
    store = _SilentStore()
    store.saves = saves
    language, text = SAID[home]
    assert _say(tmp_path, store, home, text, language) == ("failed", UNSURE[language])


def test_har3_a_read_that_got_no_reply_keeps_the_items_own_words(tmp_path: Path) -> None:
    status, spoken = _say(tmp_path, _SilentReads(), "home-a", "show the list", "en")
    assert (status, spoken) == ("failed", "I couldn't read the list.")

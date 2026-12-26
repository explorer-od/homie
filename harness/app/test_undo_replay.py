"""A repeat of an add that was undone says so, and saves nothing again (REC-3)."""

import json
from pathlib import Path

import pytest

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_request_1 import Request
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore

PARTS = ("mic", "speaker", "screen")
LISTS_MANIFEST = Path(__file__).resolve().parents[2] / "items" / "skills" / "lists" / "item.json"
LISTS = Item.model_validate(json.loads(LISTS_MANIFEST.read_text(encoding="utf-8")))


def _runtime(tmp_path: Path) -> HomieRuntime:
    settings = Settings("127.0.0.1", 8080, tmp_path, "secret-key-for-tests")
    runtime = HomieRuntime(settings, store=FakeStore(), clock=FakeClock(100.0))
    runtime.registry.install("home-a", LISTS)
    runtime.registry.switch_on("home-a", LISTS.id)
    return runtime


def _say(runtime: HomieRuntime, request_id: str, text: str, language: str) -> Answer:
    caller = VerifiedCaller("home-a", "patch-a", "Bath", PARTS)
    request = Request(
        format="homie.request/1", request_id=request_id, text=text, held=True, language=language
    )
    return runtime.handle_request(caller, request)


@pytest.mark.parametrize(
    ("language", "add", "undo", "said"),
    [
        ("en", "milk is over", "undo", "That was already undone."),
        ("mr", "दूध संपले", "रद्द करा", "हे आधीच रद्द केले होते."),
        ("hi", "दूध ख़त्म हो गया", "वापस लो", "यह पहले ही वापस ले लिया गया था."),
    ],
)
def test_rec3_repeat_of_an_undone_add_says_it_was_undone(
    tmp_path: Path, language: str, add: str, undo: str, said: str
) -> None:
    runtime = _runtime(tmp_path)
    assert _say(runtime, "r1", add, language).status == "done"
    assert _say(runtime, "r2", undo, language).status == "done"

    replay = _say(runtime, "r1", add, language)
    assert (replay.status, replay.spoken, replay.shown) == ("done", said, said)
    assert list(runtime.records.read("home-a", LISTS.collections[0])) == []

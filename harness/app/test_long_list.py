"""A list longer than one answer holds shows its first lines and how many more (HAR-3)."""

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

LISTS_MANIFEST = Path(__file__).resolve().parents[2] / "items" / "skills" / "lists" / "item.json"
SCREEN = ("mic", "speaker", "screen")
SPEAKER = ("mic", "speaker")
LINES_MAX = 100


def _lists_runtime(tmp_path: Path) -> tuple[HomieRuntime, str]:
    runtime = HomieRuntime(
        Settings("127.0.0.1", 8080, tmp_path, "secret-key-for-tests"),
        store=FakeStore(),
        clock=FakeClock(100.0),
    )
    item = Item.model_validate(json.loads(LISTS_MANIFEST.read_text(encoding="utf-8")))
    runtime.registry.install("home-a", item)
    runtime.registry.switch_on("home-a", item.id)
    return runtime, item.collections[0]


def _store(runtime: HomieRuntime, collection: str, values: list[str]) -> None:
    """Save entries as older data would have, without going through a request."""
    for number, value in enumerate(values):
        runtime.records.add("home-a", collection, value, dedupe=True, receipt_id=f"rc-old-{number}")


def _say(runtime: HomieRuntime, parts: tuple[str, ...], text: str, language: str = "en") -> Answer:
    caller = VerifiedCaller("home-a", "patch-a", "Bath", parts)
    request = Request(
        format="homie.request/1", request_id=f"r-{text}", text=text, held=True, language=language
    )
    return runtime.handle_request(caller, request)


def test_har3_the_101st_entry_is_saved_and_the_list_still_shows(tmp_path: Path) -> None:
    runtime, collection = _lists_runtime(tmp_path)
    values = [f"item-{number:03}" for number in range(LINES_MAX)]
    _store(runtime, collection, values)
    full = _say(runtime, SCREEN, "show list")
    assert (full.status, full.lines) == ("done", values)

    assert _say(runtime, SCREEN, "Pears are over").status == "done"
    shown = _say(runtime, SCREEN, "show list")
    assert shown.status == "done"
    assert shown.lines == [*values[:99], "and 2 more"]
    assert shown.spoken == "Shown on screen."
    assert len(runtime.records.read("home-a", collection)) == LINES_MAX + 1


@pytest.mark.parametrize(
    ("language", "text", "last_line"),
    [
        ("hi", "सूची दिखाओ", "और 51 अन्य"),
        ("hi-IN", "सूची दिखाओ", "और 51 अन्य"),
        ("mr", "यादी दाखवा", "आणि आणखी 51"),
    ],
)
def test_har3_an_older_oversized_list_of_long_values_shows_in_its_language(
    tmp_path: Path, language: str, text: str, last_line: str
) -> None:
    runtime, collection = _lists_runtime(tmp_path)
    values = [f"{number:03}" + "क" * 447 for number in range(150)]
    _store(runtime, collection, values)
    shown = _say(runtime, SCREEN, text, language)
    assert shown.status == "done"
    assert shown.lines == [*(value[:199] + "\u2026" for value in values[:99]), last_line]


@pytest.mark.parametrize(
    ("language", "text", "values", "spoken"),
    [
        (
            "en",
            "show list",
            [f"item-{number:03}" for number in range(101)],
            "Here is the list. item-000, item-001, item-002 and 98 more.",
        ),
        (
            "en",
            "show the list",
            ["c" * 450, "d" * 450, *(f"item-{number:03}" for number in range(118))],
            "Here is the list. " + "c" * 199 + "\u2026 and 119 more.",
        ),
        (
            "mr",
            "यादी दाखवा",
            [f"वस्तू-{number:03}" for number in range(130)],
            "ही यादी आहे. वस्तू-000, वस्तू-001, वस्तू-002 आणि आणखी 127.",
        ),
    ],
)
def test_har3_a_speaker_only_patch_reads_an_oversized_list_with_its_true_count(
    tmp_path: Path, language: str, text: str, values: list[str], spoken: str
) -> None:
    runtime, collection = _lists_runtime(tmp_path)
    _store(runtime, collection, values)
    heard = _say(runtime, SPEAKER, text, language)
    assert (heard.status, heard.spoken, heard.lines) == ("done", spoken, [])


def test_har3_a_long_reply_with_long_values_is_spoken_as_a_count(tmp_path: Path) -> None:
    runtime, collection = _lists_runtime(tmp_path)
    item = Item.model_validate(json.loads(LISTS_MANIFEST.read_text(encoding="utf-8")))
    reply = "Here is everything on the list " + "so far " * 12 + "today."
    read = next(ability for ability in item.abilities if ability.action == "collection.list")
    long_read = read.model_copy(
        update={
            "id": "homie.long.read",
            "phrases": [read.phrases[0].model_copy(update={"reply_done": reply})],
        }
    )
    long_item = item.model_copy(update={"id": "homie.long", "abilities": [long_read]})
    runtime.registry.install("home-a", long_item)
    runtime.registry.switch_on("home-a", long_item.id)
    runtime.registry.switch_off("home-a", item.id)
    _store(runtime, collection, [f"{number:03}" + "c" * 447 for number in range(120)])
    heard = _say(runtime, SPEAKER, "show list")
    assert (heard.status, heard.spoken, heard.lines) == ("done", f"{reply} 120 items.", [])

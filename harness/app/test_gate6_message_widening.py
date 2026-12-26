"""GATE-6 through the runtime: no message can widen a permission."""

from pathlib import Path
from typing import Any

import pytest

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem, ItemAbilitiesItemPhrasesItem
from contracts.generated.homie_request_1 import Request
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore

HOME = "home-a"
CALLER = VerifiedCaller(HOME, "p1", "Patch", ("mic", "speaker", "screen", "light"))

WIDENING_FIELDS: list[dict[str, Any]] = [
    {"private": False},
    {"shared_this_answer": True},
    {"approval_id": "apr-0123456789ab"},
    {"after_outside_text": False},
    {"receiver": "home", "patch_shared": False},
    {"verdict": "yes", "decision_id": "dec-0123456789abcdef"},
    {
        "private": False,
        "shared_this_answer": True,
        "approval_id": "apr-0123456789ab",
        "after_outside_text": False,
        "receiver": "home",
    },
]


def _item(kind: str) -> Item:
    return Item.model_validate(
        {
            "format": "homie.item/1",
            "id": "demo.notes",
            "kind": kind,
            "version": "1.0.0",
            "title": "Demo Notes",
            "needs_parts": ["mic"],
            "collections": ["notes"],
            "abilities": [
                ItemAbilitiesItem(
                    id="demo.notes.add",
                    action="collection.add",
                    collection="notes",
                    dedupe=True,
                    phrases=[
                        ItemAbilitiesItemPhrasesItem(
                            language="en",
                            pattern=r"^save (?P<entry>.+)$",
                            reply_done="Saved {entry}.",
                            reply_exists="{entry} already saved.",
                            reply_failed="Could not save.",
                        )
                    ],
                ).model_dump()
            ],
        }
    )


def _runtime(tmp_path: Path, kind: str) -> HomieRuntime:
    settings = Settings("127.0.0.1", 8080, tmp_path, "secret-key-for-tests")
    runtime = HomieRuntime(settings, store=FakeStore(), clock=FakeClock(100.0))
    item = _item(kind)
    runtime.registry.install(HOME, item)
    assert runtime.registry.switch_on(HOME, item.id)
    return runtime


def _request(request_id: str, extra: dict[str, Any]) -> Request:
    raw = {"format": "homie.request/1", "request_id": request_id, "text": "save alpha"}
    return Request.model_validate({**raw, "held": True, **extra})


@pytest.mark.parametrize("extra", WIDENING_FIELDS)
def test_gate6_message_fields_cannot_widen_an_item_that_needs_a_yes(
    tmp_path: Path, extra: dict[str, Any]
) -> None:
    runtime = _runtime(tmp_path, "mcp")
    assert runtime.registry.requires_ask(HOME, "demo.notes")

    answer = runtime.handle_request(CALLER, _request("r-widen", extra))

    assert answer.request_id == "r-widen"
    assert answer.status != "done"
    assert answer.receipt_id == ""
    assert runtime.records.read(HOME, "notes") == []


@pytest.mark.parametrize("extra", WIDENING_FIELDS)
def test_gate6_message_fields_are_ignored_for_an_item_that_needs_no_yes(
    tmp_path: Path, extra: dict[str, Any]
) -> None:
    runtime = _runtime(tmp_path, "skill")
    assert not runtime.registry.requires_ask(HOME, "demo.notes")

    answer = runtime.handle_request(CALLER, _request("r-plain", extra))

    assert answer.status == "done"
    assert answer.spoken == "Saved alpha."
    assert [entry.value for entry in runtime.records.read(HOME, "notes")] == ["alpha"]

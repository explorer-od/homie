"""What one request leaves in the log, on every way it can go (REC-5, HAR-3)."""

from pathlib import Path
from typing import Any

import pytest

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from harness.app.test_request_log_support import (
    DIARY,
    MARKER,
    NOTES,
    House,
    make_house,
    make_item,
    paired,
)
from harness.ports.errors import PortTimeoutError, StorageFullError
from harness.ports.log import Value
from harness.ports.storage import StoredEntry, WriteOutcome


@pytest.fixture
def house(tmp_path: Path) -> House:
    return make_house(tmp_path)


def test_har3_one_request_can_be_followed_from_arrival_to_answer(house: House) -> None:
    house.say(house.kitchen, f"note {MARKER}")
    house.runtime.web_door.sent(
        house.kitchen, Answer(format="homie.answer/1", request_id=f"{MARKER}-1", status="done")
    )
    [trace] = {line["trace"] for line in house.log.lines}
    assert str(trace).startswith("tr-")
    told = [
        {k: v for k, v in line.items() if k not in ("time", "trace")} for line in house.log.lines
    ]
    ability = {"item": NOTES, "ability": f"{NOTES}.add"}
    assert told == [
        {
            "level": "info",
            "event": "request.arrived",
            "patch": house.kitchen.patch_id,
            "kind": "request",
            "language": "en",
            "chars": len(f"note {MARKER}"),
        },
        {"level": "info", "event": "request.understood", "result": "match", **ability},
        {
            "level": "info",
            "event": "gate.decided",
            "verdict": "yes",
            "reason": "allowed",
            **ability,
        },
        {
            "level": "info",
            "event": "ability.ended",
            **ability,
            "status": "done",
            "reason": "added",
            "saved": "yes",
            "ms": 0,
        },
        {"level": "info", "event": "request.answered", "status": "done", "ms": 0},
        {"level": "info", "event": "answer.sent"},
    ]


def test_har3_two_homes_mixed_together_never_share_a_trace(house: House) -> None:
    house.say(house.kitchen, "note salt")
    house.say(house.study, "write salt")
    house.say(house.kitchen, "read note", f"{MARKER}-2")
    by_trace: dict[Value, set[Value]] = {}
    for line in house.log.lines:
        by_trace.setdefault(line["trace"], set()).add(line.get("item", ""))
    assert [items - {""} for items in by_trace.values()] == [{NOTES}, {DIARY}, {NOTES}]


def test_har3_a_repeat_has_the_trace_of_the_first_and_is_marked(house: House) -> None:
    house.say(house.kitchen, "note salt")
    house.say(house.kitchen, "note salt")
    house.say(house.kitchen, "note salt", "another")
    ended = [line for line in house.log.lines if line["event"] == "ability.ended"]
    assert [(line["reason"], line["saved"], line.get("repeat")) for line in ended] == [
        ("added", "yes", None),
        ("exists", "no", True),
        ("exists", "no", None),
    ]
    assert ended[0]["trace"] == ended[1]["trace"] != ended[2]["trace"]


def test_har3_undo_and_a_read_say_whether_anything_was_saved(house: House) -> None:
    house.say(house.kitchen, "note salt")
    house.say(house.kitchen, "read note", "r2")
    house.say(house.kitchen, "undo note", "r3")
    house.say(house.kitchen, "undo note", "r4")
    ended = [t for t in house.told("status", "reason", "saved") if t[0] == "ability.ended"]
    assert [t[1:] for t in ended] == [
        ("done", "added", "yes"),
        ("done", "listed", "no"),
        ("done", "removed", "yes"),
        ("failed", "missing", "no"),
    ]


def test_har3_a_refusal_says_who_refused_and_why(house: House) -> None:
    say, runtime = house.say, house.runtime
    say(house.kitchen, "what is the weather")
    say(house.kitchen, "note " + "x" * 300, "r2")
    say(paired(runtime, "home-b", approver=True), "write salt", "r3")
    runtime.registry.install("home-b", make_item(DIARY, "write", about="person"))
    runtime.registry.switch_on("home-b", DIARY)
    say(house.study, "write salt", "r4")
    runtime.stop()
    say(house.kitchen, "note salt", "r5")
    names = ("result", "verdict", "status", "reason")
    assert [t for t in house.told(*names) if t[0] != "request.arrived"] == [
        ("request.understood", "unsupported"),
        ("request.answered", "unsupported"),
        ("request.understood", "match"),
        ("request.refused", "too_long"),
        ("request.answered", "failed"),
        ("request.refused", "only_approves"),
        ("request.answered", "refused"),
        ("request.understood", "match"),
        ("gate.decided", "no", "private_to_phone"),
        ("ability.ended", "refused", "invalid_decision"),
        ("request.answered", "failed"),
        ("server.stopping",),
        ("request.refused", "stopping"),
        ("request.answered", "failed"),
    ]


def test_rec5_a_full_disk_is_named_and_nothing_counts_as_saved(house: House) -> None:
    house.store.fail_full = True
    assert house.say(house.kitchen, "note salt").status == "failed"
    [ended] = [line for line in house.log.lines if line["event"] == "ability.ended"]
    assert (ended["level"], ended["status"], ended["error"], ended["saved"]) == (
        "error",
        "failed",
        "StorageFullError",
        "no",
    )


def test_har3_a_disk_that_fills_up_at_the_save_or_the_undo_is_named(
    house: House, monkeypatch: pytest.MonkeyPatch
) -> None:
    house.say(house.kitchen, "note salt")

    def filled(*_args: Any, **_more: Any) -> WriteOutcome:
        raise StorageFullError("no room")

    monkeypatch.setattr(house.store, "append_entry", filled)
    house.say(house.kitchen, "note pepper", "r2")
    house.store.fail_full = True
    house.say(house.kitchen, "undo note", "r3")
    ended = [line for line in house.log.lines if line["event"] == "ability.ended"]
    assert [line.get("error") for line in ended] == [None, "StorageFullError", "StorageFullError"]


def test_har3_a_save_that_may_have_happened_is_logged_as_unknown(
    house: House, monkeypatch: pytest.MonkeyPatch
) -> None:
    save = house.store.append_entry

    def late(*args: Any, **more: Any) -> WriteOutcome:
        save(*args, **more)
        house.clock.advance(2.0)
        raise PortTimeoutError(f"too late to keep {MARKER}")

    monkeypatch.setattr(house.store, "append_entry", late)
    house.say(house.kitchen, "note salt")
    [ended] = [line for line in house.log.lines if line["event"] == "ability.ended"]
    assert (ended["status"], ended["saved"], ended["error"], ended["ms"]) == (
        "uncertain",
        "unknown",
        "PortTimeoutError",
        2000,
    )
    assert house.log.lines[-1]["ms"] == ended["ms"]


def test_har3_a_crash_names_the_error_and_the_line_of_code(
    house: House, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(_home: str, _collection: str, *, deadline_s: float) -> list[StoredEntry]:
        raise KeyError(f"{MARKER} within {deadline_s}")

    monkeypatch.setattr(house.store, "list_entries", broken)
    assert house.say(house.kitchen, "read note").status == "failed"
    [crash] = [line for line in house.log.lines if line["event"] == "request.crashed"]
    assert (crash["level"], crash["error"]) == ("error", "KeyError")
    file, number = str(crash["place"]).split(":")
    code = (Path(__file__).resolve().parents[2] / file).read_text().splitlines()
    assert "raise KeyError" in code[int(number) - 1]
    assert house.told()[-1] == ("request.answered",)


def test_har3_an_approval_is_followed_like_a_request(house: House) -> None:
    phone = paired(house.runtime, "home-b", approver=True)
    asked = Approval.model_validate(
        {
            "format": "homie.approval/1",
            "approval_id": "ask-1",
            "job_id": "job-1",
            "title": MARKER,
            "details": MARKER,
            "undoable": False,
            "expires_at": 1,
            "decision": "yes",
        }
    )
    house.runtime.handle_approval(phone, asked)
    assert house.told("kind", "status") == [
        ("request.arrived", "approval"),
        ("request.answered", "failed"),
    ]

"""The log at the door, when parts of it fail, and what it never holds (REC-5, DOR-5)."""

import json
import re
from pathlib import Path

import pytest

from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from harness.adapters.web.http_server import HttpAuthError
from harness.app.request_log import QUIET_S
from harness.app.test_request_log_support import (
    MARKER,
    PATCH_ADDRESS,
    House,
    make_house,
)
from harness.ports.log import UNFIT, WORDS


@pytest.fixture
def house(tmp_path: Path) -> House:
    return make_house(tmp_path)


def test_rec5_a_caller_turned_away_is_logged_without_its_address(house: House) -> None:
    door = house.runtime.web_door
    for number in range(6):
        with pytest.raises(HttpAuthError):
            door.verify(f"{MARKER}{number}", PATCH_ADDRESS)
    house.clock.advance(QUIET_S - 1)
    house.runtime.front_door.issue_code("home-b")
    with pytest.raises(HttpAuthError):
        door.pair(Pair(format="homie.pair/1", code=MARKER, label=MARKER, parts=["mic"]), "10.0.0.6")
    # Three wrong keys, then one line for the slowed-down source however often it tries.
    assert house.told("step", "reason") == [
        ("door.refused", "key", "unauthorized"),
        ("door.refused", "key", "unauthorized"),
        ("door.refused", "key", "unauthorized"),
        ("door.refused", "key", "rate_limited"),
        ("door.refused", "pair", "unauthorized"),
    ]
    assert len({line["trace"] for line in house.log.lines}) == len(house.log.lines)


def test_dor5_a_source_still_slowed_after_a_minute_is_logged_again(house: House) -> None:
    door = house.runtime.web_door
    for step_s in (0.0, 0.0, 0.0, 0.0, QUIET_S, 0.0, 0.0, 0.0):
        house.clock.advance(step_s)
        with pytest.raises(HttpAuthError):
            door.verify("wrong", PATCH_ADDRESS)
    slowed = [t for t in house.told("reason") if t[1] == "rate_limited"]
    assert len(slowed) == len(["first minute", "second minute"])


def test_dor5_a_key_store_that_cant_be_read_is_an_error_and_named(house: House) -> None:
    house.store.fail_timeout = True
    with pytest.raises(HttpAuthError):
        house.runtime.web_door.verify("any", PATCH_ADDRESS)
    assert house.told("level", "reason", "error") == [
        ("door.refused", "error", "unavailable", "PortTimeoutError")
    ]


def test_dor3_a_removed_patch_is_logged_at_its_hello(house: House) -> None:
    house.runtime.front_door.remove(house.kitchen.home_id, house.kitchen.patch_id)
    hello = Hello(format="homie.hello/1", working_parts=["mic"])
    with pytest.raises(HttpAuthError):
        house.runtime.web_door.hello(house.kitchen, hello)
    assert house.told("step", "reason") == [("door.refused", "hello", "unauthorized")]


def test_har3_an_answer_the_patch_never_got_is_logged_as_lost(house: House) -> None:
    house.runtime.web_door.lost(house.kitchen, "r1", "ConnectionResetError")
    house.runtime.web_door.failed(house.kitchen, "r1", "JSONDecodeError")
    assert house.told("error") == [
        ("answer.lost", "ConnectionResetError"),
        ("message.failed", "JSONDecodeError"),
    ]


def test_har3_a_log_that_fails_never_stops_a_request(house: House) -> None:
    house.log.fail_timeout = True
    assert house.say(house.kitchen, "note salt").status == "done"
    assert house.log.lines == []
    house.log.fail_timeout = False
    assert house.say(house.kitchen, "note pepper", "r2").status == "done"
    assert house.told()[0] == ("request.arrived",)


def test_har3_a_clock_that_fails_is_logged_like_any_other_fault(house: House) -> None:
    house.clock.fail_timeout = True
    assert house.say(house.kitchen, "note salt").status == "failed"
    assert house.told("error")[-2:] == [
        ("request.crashed", "PortTimeoutError"),
        ("request.answered",),
    ]


def test_rec5_no_line_holds_a_word_that_was_said_or_a_name(house: House) -> None:
    for number, text in enumerate(
        [f"note {MARKER}", "read note", "undo note", f"{MARKER}?", f"note {MARKER * 40}"]
    ):
        for full in (False, True):
            house.store.fail_full = full
            house.say(house.kitchen, text, f"{MARKER}-{number}-{full}")
    assert len(house.log.lines) > len("every step")
    assert MARKER not in json.dumps(house.log.lines)
    assert UNFIT not in [value for line in house.log.lines for value in line.values()]


def test_rec5_every_reason_the_harness_gives_is_on_the_list_of_the_log() -> None:
    """A reason that is not on the list would be written as "?", which helps nobody."""
    harness = Path(__file__).resolve().parents[1]
    given: set[str] = set()
    for path in ("gate/gate.py", "runner/runner.py", "adapters/sqlcipher/rows.py"):
        for line in (harness / path).read_text(encoding="utf-8").splitlines():
            if re.search(r'reason|(no|ask|None|classified)"?, "|^ +return "[a-z_]+"$', line):
                given |= set(re.findall(r'"([a-z_]+)"', line))
    given -= WORDS["verdict"] | WORDS["status"]
    assert {"added", "timeout", "removed", "not_allowed", "changed_ability"} <= given
    assert given <= WORDS["reason"]

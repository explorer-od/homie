"""What is compared of a run, and what the page may ask for."""

import json

import pytest

from docs.walkthrough.asked import read
from docs.walkthrough.compare import brief
from docs.walkthrough.judge import judge


def recorded(number: str) -> dict:
    """The same thing happening twice, with other numbers handed out."""
    answer = {"format": "homie.answer/1", "request_id": "b-1", "status": "done", "lines": []}
    answer |= {"spoken": "Added Tea.", "receipt_id": f"rc-{number}"}
    row = {"value": "Tea", "entry_id": "e-1", "receipt_id": f"rc-{number}"}
    line = {"event_type": "collection.add", "detail": "result=added", "event_id": number}
    return {
        "result": {"http": 101, "sent": [answer]},
        "changes": [
            {"home": "a", "where": "entries", "what": "added", "row": row},
            {"home": "a", "where": "settings", "key": f"job_last/patch-{number}", "after": ""},
            {"home": "a", "where": "log", "what": "added", "row": line},
        ],
        "developer_log": [f"job=job-{number} burst=finished rounds=1"],
        "calls": [{"fn": "Door.verify"}, {"fn": "Gate.decide"}],
    }


def test_wlk6_numbers_handed_out_anew_are_no_difference():
    before, now = brief(recorded("468f331e4980")), brief(recorded("0c1d2e3f4a5b"))
    assert judge(before, [], now).state == "passed"


def test_wlk6_what_is_compared_holds_answer_list_log_and_steps():
    found = brief(recorded("468f331e4980"))
    assert found["answers"][0]["spoken"] == "Added Tea."
    assert found["stored"] == ["added Tea"]
    assert found["steps"] == ["Door.verify", "Gate.decide"]
    assert any("collection.add result=added" in line for line in found["noted"])
    assert any("burst=finished" in line for line in found["noted"])


def test_wlk6_a_refusal_at_the_door_is_an_answer():
    refused = {"http": 401, "body": {"error": "unauthorized"}}
    run = {**recorded("a"), "result": [refused, {"first": recorded("b")["result"]}]}
    answers = brief(run)["answers"]
    assert answers[0] == {"http": 401, "error": "unauthorized"}
    assert answers[1]["status"] == "done"


def test_wlk6_a_run_that_broke_says_so():
    assert "KeyError" in brief({"broken": "KeyError: 'x'"})["broken"]


def test_wlk7_a_typed_request_is_read():
    body = {"said": [{"at": "kitchen", "text": "Tea is over", "language": "en"}], "home": "good"}
    found = read(json.dumps(body).encode())
    assert (found.said, found.home) == ([("kitchen", "Tea is over", "en")], "good")


SAID = {"at": "kitchen", "text": "Tea is over", "language": "en"}


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"[]",
        b"\xff",
        b"[" * 100_000,
        {},
        {"said": []},
        {"said": "Tea"},
        {"said": [{**SAID, "at": "cellar"}]},
        {"said": [{**SAID, "at": ["kitchen"]}]},
        {"said": [{**SAID, "language": "xx"}]},
        {"said": [{**SAID, "text": 7}]},
        {"said": [{**SAID, "text": "x" * 1001}]},
        {"said": [SAID] * 21},
        {"said": [SAID], "home": "../etc"},
        {"said": [SAID], "home": 5},
    ],
)
def test_wlk7_a_request_that_makes_no_sense_is_refused(body: bytes | dict):
    with pytest.raises(ValueError):
        read(body if isinstance(body, bytes) else json.dumps(body).encode())

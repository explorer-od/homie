"""The check of a checkout, and who may ask for one."""

import pytest

from docs.walkthrough.judge import judge
from docs.walkthrough.serve import allowed

RAN = {
    "answers": [{"status": "done", "spoken": "Added Tea to the list."}],
    "stored": ["added Tea"],
    "steps": ["Door.verify", "Planner.plan", "Gate.decide", "Runner.run"],
}
SAYS_DONE = {"answer": 0, "field": "status", "is": "done"}
NOTHING_STORED = {"stored": []}


def ran(**changed: object) -> dict:
    return {**RAN, **changed}


def test_wlk6_the_same_run_passes():
    assert judge(RAN, [SAYS_DONE], ran()).state == "passed"


def test_wlk6_a_step_that_is_new_is_a_change_and_is_named():
    steps = ["Door.verify", "Planner.plan", "Registry.find", "Gate.decide", "Runner.run"]
    found = judge(RAN, [SAYS_DONE], ran(steps=steps))
    assert (found.state, found.step) == ("changed", 2)
    assert "Registry.find" in found.why
    assert "Gate.decide" in found.why


@pytest.mark.parametrize("length", [2, 6])
def test_wlk6_a_run_that_ends_early_or_goes_on_is_a_change(length: int):
    steps = [*RAN["steps"], "Runner.again", "Runner.more"][:length]
    found = judge(RAN, [], ran(steps=steps))
    assert (found.state, found.step) == ("changed", min(length, 4))


def test_wlk6_another_answer_is_a_change_when_nothing_states_it():
    answers = [{"status": "done", "spoken": "Tea is on the list."}]
    found = judge(RAN, [SAYS_DONE], ran(answers=answers))
    assert found.state == "changed"
    assert "Added Tea to the list." in found.why
    assert "Tea is on the list." in found.why


def test_wlk6_something_else_stored_is_a_change():
    assert judge(RAN, [], ran(stored=[])).state == "changed"


@pytest.mark.parametrize("answers", [[{"status": "failed", "spoken": "No."}], [], [{}]])
def test_wlk6_a_broken_promise_is_a_failure(answers: list):
    found = judge(RAN, [SAYS_DONE], ran(answers=answers))
    assert found.state == "failed"
    assert "done" in found.why


def test_wlk6_a_known_fault_never_passes():
    found = judge(RAN, [{**NOTHING_STORED, "fault": "It is stored although it says no."}], ran())
    assert found.state == "known fault"
    assert found.why == "It is stored although it says no."


def test_wlk6_a_known_fault_that_is_gone_is_told():
    now = ran(stored=[])
    assert judge(RAN, [{**NOTHING_STORED, "fault": "It is stored."}], now).state == "fixed"


def test_wlk6_a_run_that_breaks_is_a_failure():
    found = judge(RAN, [], {"broken": "AttributeError: no such name"})
    assert found.state == "failed"
    assert "AttributeError" in found.why


def test_wlk6_a_run_with_a_known_fault_that_differs_otherwise_is_a_change():
    fault = {**NOTHING_STORED, "fault": "It is stored although it says no."}
    now = ran(steps=[*RAN["steps"], "Runner.again"])
    assert judge(RAN, [fault], now).state == "changed"


def test_wlk6_a_promise_can_say_what_must_not_happen():
    never = {"answer": -1, "field": "status", "not": "done"}
    assert judge(RAN, [never], ran()).state == "failed"
    assert judge(RAN, [{**never, "not": "refused"}], ran()).state == "passed"


def test_wlk6_another_line_in_the_log_is_a_change():
    before = {**RAN, "noted": ["log: add"]}
    found = judge(before, [], {**before, "noted": []})
    assert found.state == "changed"
    assert "log: add" in found.why


@pytest.mark.parametrize("host", ["127.0.0.1:8737", "localhost:8737"])
def test_wlk7_the_page_on_this_computer_may_ask(host: str):
    assert allowed(host, f"http://{host}", 8737)


@pytest.mark.parametrize(
    ("host", "origin"),
    [
        ("127.0.0.1:8737", "https://example.com"),
        ("127.0.0.1:8737", ""),
        ("127.0.0.1:8737", "null"),
        ("example.com:8737", "http://example.com:8737"),
        ("127.0.0.1:9000", "http://127.0.0.1:9000"),
        ("", ""),
    ],
)
def test_wlk7_nobody_else_may_ask(host: str, origin: str):
    assert not allowed(host, origin, 8737)

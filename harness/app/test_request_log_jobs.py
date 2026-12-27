"""Tests that a request the engine works on can be followed like any other (HAR-3, REC-5)."""

from pathlib import Path

import pytest

from contracts.generated.homie_answer_1 import Answer
from harness.adapters.file_log.file_log import read_log
from harness.app.test_engine_support import FIND, Trial
from harness.ports.engine import BurstResult, Goal
from harness.ports.log import Value

ADD = "homie.lists.add"
MARKER = "zanzibar"  # a private word that no log line may hold
ASKED = f"what does {MARKER} cost there"
Told = list[tuple[Value, ...]]


def _lines(trial: Trial, data_dir: Path) -> list[dict[str, Value]]:
    trial.runtime.log.flush(deadline_s=5.0)
    return list(read_log(data_dir / "logs"))


def _by_trace(lines: list[dict[str, Value]], *names: str) -> list[Told]:
    """The lines of each trace in the order the traces began, with the named fields they have."""
    found: dict[Value, Told] = {}
    for line in lines:
        if line["trace"]:
            told = (line["event"], *(line[name] for name in names if name in line))
            found.setdefault(line["trace"], []).append(told)
    return list(found.values())


def test_har3_a_job_of_the_engine_is_followed_from_arrival_to_answer(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(ADD, MARKER)], "It is on the list."]
    assert trial.say(f"please get {MARKER}").status == "done"
    assert _by_trace(
        _lines(trial, tmp_path), "result", "verdict", "ability", "status", "saved"
    ) == [
        [
            ("request.arrived",),
            ("request.understood", "unsupported"),
            ("gate.decided", "yes", ADD),
            ("ability.ended", ADD, "done", "yes"),
            ("engine.ended", "finished"),
            ("request.answered", "done"),
        ]
    ]


def test_har3_a_yes_on_the_phone_is_followed_with_the_request_that_asked(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, MARKER)], "Rs 120."]
    trial.say(ASKED)
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    trial.runtime.handle_approval(trial.phone, asked.model_copy(update={"decision": "yes"}))
    request, approval = _by_trace(_lines(trial, tmp_path), "verdict", "status")
    assert request == [
        ("request.arrived",),
        ("request.understood",),
        ("gate.decided", "ask"),
        ("engine.ended", "waiting"),
        ("request.answered", "ask"),
        ("gate.decided", "yes"),
        ("ability.ended", "done"),
        ("engine.ended", "finished"),
    ]
    assert approval == [("request.arrived",), ("request.answered", "done")]


def test_har3_undo_of_a_job_is_followed_with_the_request_to_undo(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(ADD, MARKER)], "It is on the list."]
    trial.say(f"please get {MARKER}", "r1")
    trial.say("undo", "r2")
    _job, undo = _by_trace(_lines(trial, tmp_path), "verdict", "status", "saved")
    assert undo == [
        ("request.arrived",),
        ("request.understood",),
        ("gate.decided", "yes"),
        ("ability.ended", "done", "yes"),
        ("request.answered", "done"),
    ]


def _crash(goal: Goal, *_args: object, **_more: object) -> BurstResult:
    """An engine whose own code has a bug: it breaks in a way no port promises."""
    raise RuntimeError(goal.text)


def test_har3_a_crash_in_the_engine_is_followed_to_its_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trial = Trial(tmp_path)
    monkeypatch.setattr(trial.engine, "burst", _crash)
    assert trial.say(ASKED).status == "failed"
    [request] = _by_trace(_lines(trial, tmp_path), "status", "error")
    assert request[2:] == [
        ("engine.ended", "failed", "RuntimeError"),
        ("request.crashed", "RuntimeError"),
        ("request.answered", "failed"),
    ]


def test_rec5_no_word_said_to_or_by_the_engine_is_in_the_log_or_the_output(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(ADD, MARKER), (MARKER, "x"), (FIND, MARKER)], f"{MARKER} is there."]
    answers: list[Answer] = [trial.say(ASKED, f"{MARKER}-1")]
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    answers.append(
        trial.runtime.handle_approval(trial.phone, asked.model_copy(update={"decision": "yes"}))
    )
    assert [answer.status for answer in answers] == ["ask", "done"]
    lines = _lines(trial, tmp_path)
    assert [line["event"] for line in lines].count("ability.ended") == len([ADD, MARKER, FIND])
    assert "?" not in [value for line in lines for value in line.values()]
    out, err = capfd.readouterr()
    assert (MARKER not in str(lines), out, err) == (True, "", "")

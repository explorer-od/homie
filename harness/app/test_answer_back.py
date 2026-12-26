"""After a yes on the phone, the answer also reaches the patch that asked (HAR-3)."""

from pathlib import Path

from harness.app.test_engine_support import FIND, Trial


def _ask_and_approve(trial: Trial, request_id: str) -> None:
    trial.engine.script = [[(FIND, "shampoo")], "It costs Rs 120."]
    trial.say("what does shampoo cost there", request_id=request_id)
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    trial.runtime.handle_approval(trial.phone, asked.model_copy(update={"decision": "yes"}))


def test_har3_the_patch_is_given_the_answer_once_when_it_next_connects(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    assert trial.runtime.held_answers(trial.patch) == []
    _ask_and_approve(trial, "r1")
    assert trial.runtime.held_answers(trial.phone) == []
    [answer] = trial.runtime.held_answers(trial.patch)
    assert (answer.request_id, answer.status, answer.shown) == ("r1", "done", "It costs Rs 120.")
    assert trial.runtime.held_answers(trial.patch) == []


def test_har3_only_the_latest_few_answers_are_held(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    for number in range(7):
        _ask_and_approve(trial, f"r{number}")
    held = trial.runtime.held_answers(trial.patch)
    assert [a.request_id for a in held] == ["r2", "r3", "r4", "r5", "r6"]

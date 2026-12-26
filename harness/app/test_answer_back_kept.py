"""A held answer stays until the patch can show or say it (HAR-3, DEL-1)."""

from dataclasses import replace
from pathlib import Path

from harness.app.test_engine_support import FIND, Trial


def test_har3_an_answer_waits_for_a_patch_with_a_working_output(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "shampoo")], "It costs Rs 120."]
    trial.say("what does shampoo cost there")
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    trial.runtime.handle_approval(trial.phone, asked.model_copy(update={"decision": "yes"}))
    assert trial.runtime.held_answers(replace(trial.patch, parts=("mic",))) == []
    [answer] = trial.runtime.held_answers(trial.patch)
    assert answer.shown == "It costs Rs 120."

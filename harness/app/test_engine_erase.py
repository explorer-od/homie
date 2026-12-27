"""Erasing a home also forgets the answers held in memory for its patches (REC-4)."""

from pathlib import Path

from harness.app.test_engine_support import FIND, HOME, Trial


def test_rec4_an_erased_home_leaves_no_answer_waiting_for_its_patch(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "soap")], "Found."]
    trial.runtime.handle_request(trial.patch, trial.request("price of soap"))
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    trial.runtime.handle_approval(trial.phone, asked.model_copy(update={"decision": "yes"}))

    trial.runtime.front_door.erase_home(HOME)

    assert trial.runtime.desk.held(trial.patch) == []

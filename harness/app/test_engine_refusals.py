"""What the running server refuses: a private phrase, a removed patch, a reused request id."""

from pathlib import Path

from contracts.generated.homie_item_1 import Item
from harness.app.test_engine_support import FIND, HOME, LISTS, Trial


def test_gate3_a_private_ability_is_not_answered_at_a_shared_patch(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    lists = Item.model_validate_json(LISTS.read_text(encoding="utf-8"))
    private = [a.model_copy(update={"about": "person"}) for a in lists.abilities]
    trial.runtime.registry.install(HOME, lists.model_copy(update={"abilities": private}))
    trial.runtime.registry.switch_on(HOME, lists.id)

    answer = trial.runtime.handle_request(trial.patch, trial.request("shampoo is over"))

    assert answer.status == "failed"
    assert trial.runtime.records.read(HOME, "shopping") == []


def test_run1_a_yes_does_not_run_the_job_of_a_removed_patch(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "soap")]]
    trial.runtime.handle_request(trial.patch, trial.request("price of soap"))
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    trial.runtime.front_door.remove(HOME, trial.patch.patch_id)

    trial.runtime.handle_approval(trial.phone, asked.model_copy(update={"decision": "yes"}))

    assert trial.tools.calls == []


def test_run3_a_request_id_used_for_other_words_is_refused(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = ["It is soap.", "Never."]
    trial.runtime.handle_request(trial.patch, trial.request("what is this"))

    answer = trial.runtime.handle_request(trial.patch, trial.request("what is that"))

    assert answer.status == "refused"
    assert len(trial.engine.goals) == 1

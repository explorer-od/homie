"""Two homes and two approving phones never see or answer each other's waits (DOR-1, R9)."""

from pathlib import Path

from contracts.generated.homie_pair_1 import Pair
from harness.app.test_engine_support import FIND, SHOP, Trial
from harness.front_door.door import VerifiedCaller

OTHER = "home-other"


def _pair(trial: Trial, *, approver: bool) -> VerifiedCaller:
    door = trial.runtime.front_door
    code = door.issue_code(OTHER, approver=approver)
    message = Pair(format="homie.pair/1", code=code, label="x", parts=["mic", "screen"])
    return door.verify(door.pair(message).token)


def test_dor1_two_homes_two_phones_the_same_request(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.runtime.registry.install(OTHER, SHOP)
    trial.runtime.registry.switch_on(OTHER, SHOP.id)
    patch, phone = _pair(trial, approver=False), _pair(trial, approver=True)
    trial.engine.script = [[(FIND, "soap")], [(FIND, "soap")], "Here.", "Not allowed."]
    assert trial.say("price of soap").status == "ask"
    theirs = trial.request("price of soap")
    assert trial.runtime.handle_request(patch, theirs).status == "ask"
    [mine] = trial.runtime.waiting_approvals(trial.phone)
    [other] = trial.runtime.waiting_approvals(phone)
    assert mine.approval_id != other.approval_id
    yes = mine.model_copy(update={"decision": "yes"})
    assert trial.runtime.handle_approval(phone, yes).status == "failed"
    assert trial.tools.calls == []
    assert trial.runtime.handle_approval(trial.phone, yes).status == "done"
    assert trial.runtime.handle_approval(trial.phone, yes).status == "failed"
    no = other.model_copy(update={"decision": "no"})
    assert trial.runtime.handle_approval(phone, no).status == "refused"
    assert trial.tools.calls == [("demo", "find", "soap")]

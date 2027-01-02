"""A held answer reaches only the patch that asked, across homes and patches (HAR-3, DEL-1)."""

from pathlib import Path

from contracts.generated.homie_pair_1 import Pair
from harness.app.test_engine_support import FIND, SHOP, Trial
from harness.front_door.door import VerifiedCaller

OTHER = "home-other"


def _pair(
    trial: Trial, home: str, parts: list[str], *, approver: bool = False, label: str = "x"
) -> VerifiedCaller:
    door = trial.runtime.front_door
    code = door.issue_code(home, approver=approver)
    message = Pair(format="homie.pair/1", code=code, label=label, parts=parts)
    return door.verify(door.pair(message).token)


def test_har3_held_answers_never_cross_homes_or_patches(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.runtime.registry.install(OTHER, SHOP)
    trial.runtime.registry.switch_on(OTHER, SHOP.id)
    home = trial.patch.home_id
    bathroom = _pair(trial, home, ["mic", "speaker"], label="bathroom")
    theirs = _pair(trial, OTHER, ["mic", "screen"])
    their_phone = _pair(trial, OTHER, ["mic", "screen"], approver=True)
    patches = (trial.patch, bathroom, theirs)
    words = ("one", "two", "three")
    trial.engine.script = [[(FIND, w)] for w in words] + [f"Price {w}." for w in words]
    for patch, word in zip(patches, words, strict=True):
        assert trial.runtime.handle_request(patch, trial.request(word)).status == "ask"
    for phone in (trial.phone, their_phone):
        for asked in trial.runtime.waiting_approvals(phone):
            trial.runtime.handle_approval(phone, asked.model_copy(update={"decision": "yes"}))
    got = [trial.runtime.held_answers(patch) for patch in patches]
    assert [len(answers) for answers in got] == [1, 1, 1]
    spoken, shown = got[1][0], got[0][0]
    assert spoken.spoken
    assert not spoken.shown
    assert shown.shown
    assert len({got[0][0].shown, got[1][0].spoken, got[2][0].shown}) == len(patches)

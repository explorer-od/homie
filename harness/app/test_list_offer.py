"""Every engine is told the lists item's own rule, and only where it is installed (ADP-1, R13)."""

from pathlib import Path

from contracts.generated.homie_pair_1 import Pair
from harness.app.test_engine_support import SHOP, Trial

OTHER = "home-other"
ADD = "homie.lists.add"


def test_adp1_the_lists_offer_tells_any_engine_to_read_first_and_not_repeat(
    tmp_path: Path,
) -> None:
    trial = Trial(tmp_path)
    trial.runtime.registry.install(OTHER, SHOP)
    trial.runtime.registry.switch_on(OTHER, SHOP.id)
    door = trial.runtime.front_door
    message = Pair(format="homie.pair/1", code=door.issue_code(OTHER), label="x", parts=["mic"])
    other = door.verify(door.pair(message).token)
    trial.engine.script = ["a", "b"]
    trial.say("we need the usual things")
    trial.runtime.handle_request(other, trial.request("we need the usual things"))
    ours, theirs = [{o.ability_id: o.description for o in g.offers} for g in trial.engine.goals]
    assert "Read the list first. Do not add a thing that is already there" in ours[ADD]
    assert ADD not in theirs


def test_adp1_ignores_read_first_documents_best_effort_limit(tmp_path: Path) -> None:
    """Guidance is best-effort: if a model skips reading and adds a translation, both save."""
    trial = Trial(tmp_path)
    trial.engine.script = [[(ADD, "soap"), (ADD, "साबुन")], "Added."]
    answer = trial.say("add soap and sabun")
    assert answer.status == "done"
    assert trial.listed() == ["soap", "साबुन"]


def test_adp1_existing_translation_read_first_skips_duplicate(tmp_path: Path) -> None:
    """A compliant model that reads the list first sees the existing item and skips adding."""
    trial = Trial(tmp_path)
    trial.say("soap is over", request_id="r0")
    trial.engine.script = [[("homie.lists.read", "")], "Already on the list."]
    answer = trial.say("साबुन जोड़ दो", language="hi", request_id="r1")
    assert answer.status == "done"
    assert trial.listed() == ["soap"]


def test_adp1_different_item_same_house_is_still_added(tmp_path: Path) -> None:
    """Genuinely different products are still added after reading the existing list."""
    trial = Trial(tmp_path)
    trial.say("soap is over", request_id="r0")
    trial.engine.script = [[("homie.lists.read", "")], [(ADD, "milk")], "Added milk."]
    answer = trial.say("we also need milk", request_id="r1")
    assert answer.status == "done"
    assert trial.listed() == ["soap", "milk"]

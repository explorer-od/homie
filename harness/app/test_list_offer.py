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

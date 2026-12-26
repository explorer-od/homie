"""The model is told to look at a list before adding to it (ADP-1)."""

from harness.adapters.adk.engine import AdkEngine
from harness.adapters.test_adk import OFFERS, WrittenModel
from harness.ports.engine import Goal, Outcome


def _done(_ability_id: str, _value: str) -> Outcome:
    return Outcome("done")


def test_adp1_the_model_is_told_to_read_a_list_before_adding_to_it() -> None:
    model = WrittenModel(seen=[])
    AdkEngine(lambda: model).burst(
        Goal("we need soap", "hi", OFFERS), _done, max_rounds=6, deadline_s=5.0
    )
    told = model.instructions[0]
    assert "read the list first" in told
    assert "another spelling or language" in told


def test_adp1_the_rule_the_model_is_told_forbids_repeating() -> None:
    model = WrittenModel(seen=[])
    AdkEngine(lambda: model).burst(
        Goal("we need soap", "en", OFFERS), _done, max_rounds=6, deadline_s=5.0
    )
    assert "Do not add a thing that is already there" in model.instructions[0]

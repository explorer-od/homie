"""Homie's own words win over the model's when it cannot be sure (R11, HAR-3, constitution 16)."""

from pathlib import Path

import pytest

from harness.app.engine_settings import load_engine
from harness.app.test_engine_support import FIND, Trial

ADD = "homie.lists.add"
UNSURE = {
    "en": "I'm not sure that happened. Please check before asking again.",
    "hi": "पक्का नहीं कि यह हुआ. दोबारा कहने से पहले जाँच लें.",
    "mr-IN": "हे झाले की नाही नक्की नाही. पुन्हा सांगण्याआधी तपासा.",
}


@pytest.mark.parametrize("language", sorted(UNSURE))
def test_har3_an_uncertain_step_outweighs_the_models_success(tmp_path: Path, language: str) -> None:
    trial = Trial(tmp_path)
    trial.tools.fail_timeout = True
    trial.engine.script = [[(ADD, "soap"), (FIND, "soap")], "All done!"]
    trial.say("soap and its price please", language=language)
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    answer = trial.runtime.handle_approval(
        trial.phone, asked.model_copy(update={"decision": "yes"})
    )
    assert (answer.status, answer.spoken, answer.shown) == (
        "failed",
        UNSURE[language],
        UNSURE[language],
    )
    assert answer.lines == ["✓ soap", "? soap"]


def test_har3_a_model_that_says_nothing_and_did_nothing_is_not_done(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [""]
    answer = trial.say("do something new")
    assert (answer.status, answer.shown) == ("failed", "I couldn't work that out.")


def test_app1_another_engine_needs_no_google_project() -> None:
    env = {
        "HOMIE_ENGINE": "local",
        "HOMIE_ENGINE_MODEL": "a-model",
        "HOMIE_ENGINE_PRICE_IN": "1",
        "HOMIE_ENGINE_PRICE_OUT": "1",
    }
    loaded = load_engine(env, kinds={"local": ()})
    assert loaded.kind == "local"
    assert not hasattr(loaded, "project")

"""The engine in the server: asking, approving on a phone, answering, undoing (APP-1, HAR-3)."""

from dataclasses import replace
from pathlib import Path

import pytest

from contracts.generated.homie_approval_1 import Approval
from harness.app.engine_settings import load_engine
from harness.app.keys import ConfigError
from harness.app.runtime import HomieRuntime
from harness.app.settings import load_settings
from harness.app.test_engine_support import FIND, Trial, settings_for
from harness.ports.engine import FakeEngine
from harness.ports.storage import FakeStore
from harness.runner.job_types import JobConfig

ADD = "homie.lists.add"
GOOD = {
    "HOMIE_ENGINE": "adk",
    "HOMIE_ENGINE_MODEL": "a-model",
    "HOMIE_GOOGLE_PROJECT": "a-project",
    "HOMIE_ENGINE_PRICE_IN": "100",
    "HOMIE_ENGINE_PRICE_OUT": "400",
}


def test_app1_the_engine_is_off_unless_set_and_a_missing_setting_is_named(tmp_path: Path) -> None:
    assert load_engine({}).kind == "off"
    kinds = {"adk": ("HOMIE_GOOGLE_PROJECT",)}
    loaded = load_engine(
        GOOD | {"HOMIE_ENGINE_TOTAL_COST": "1000", "HOMIE_ENGINE_PROFILE": "p2"},
        kinds=kinds,
    )
    assert (loaded.kind, loaded.model, loaded.setting("HOMIE_GOOGLE_PROJECT")) == (
        "adk",
        "a-model",
        "a-project",
    )
    assert not hasattr(loaded, "project")
    assert (loaded.config.total_cost, loaded.config.version) == (1000.0, "p2")
    assert loaded.config.price_in_per_million == float(GOOD["HOMIE_ENGINE_PRICE_IN"])
    bad: list[tuple[dict[str, str], str]] = [
        ({"HOMIE_ENGINE": "other"}, "HOMIE_ENGINE"),
        ({k: v for k, v in GOOD.items() if k != "HOMIE_ENGINE_MODEL"}, "HOMIE_ENGINE_MODEL"),
        ({k: v for k, v in GOOD.items() if k != "HOMIE_GOOGLE_PROJECT"}, "HOMIE_GOOGLE_PROJECT"),
        (GOOD | {"HOMIE_ENGINE_PRICE_IN": "0"}, "HOMIE_ENGINE_PRICE_IN"),
        (GOOD | {"HOMIE_ENGINE_PRICE_OUT": "free"}, "HOMIE_ENGINE_PRICE_OUT"),
        (GOOD | {"HOMIE_ENGINE_DAY_COST": "nan"}, "HOMIE_ENGINE_DAY_COST"),
    ]
    for env, name in bad:
        with pytest.raises(ConfigError, match=name):
            load_engine(env, kinds=kinds)
    base = {"HOMIE_DATA_DIR": str(tmp_path), "HOMIE_MASTER_KEY": "a-key-for-tests-only"}
    assert load_settings(base | GOOD).engine.kind == "adk"


def test_app1_an_online_engine_serves_only_a_trial_home(tmp_path: Path) -> None:
    trial = Trial(tmp_path, mark=False)
    with pytest.raises(ConfigError, match="trial"):
        trial.runtime.web_app()
    trial.runtime.make_trial()
    assert trial.runtime.web_app()


def test_app1_an_engine_setting_with_no_engine_to_use_stops_the_start(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="HOMIE_ENGINE"):
        HomieRuntime(settings_for(tmp_path, "adk"), store=FakeStore())


def test_har3_a_request_no_phrase_knows_goes_to_the_engine(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(ADD, "shampoo"), (ADD, "soap")], "Added shampoo and soap."]
    answer = trial.say("we're out of shampoo and soap")
    assert (answer.status, answer.shown) == ("done", "Added shampoo and soap.")
    assert answer.lines == ["✓ shampoo", "✓ soap"]
    assert trial.listed() == ["shampoo", "soap"]
    undone = trial.say("undo", request_id="r2")
    assert (undone.status, undone.shown) == ("done", "Undone.")
    assert trial.listed() == []
    again = trial.say("undo", request_id="r3")
    assert again.status == "done"
    assert len(trial.engine.goals) == 1


def test_har3_a_known_phrase_never_uses_the_engine_and_takes_over_undo(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(ADD, "soap")], "Added."]
    trial.say("we are out of soap and things")
    trial.say("milk is over", request_id="r2")
    trial.say("undo", request_id="r3")
    assert trial.listed() == ["soap"]
    assert len(trial.engine.goals) == 1


def test_har3_with_the_engine_off_an_unknown_request_is_unsupported(tmp_path: Path) -> None:
    trial = Trial(tmp_path, kind="off")
    assert trial.say("do something new").status == "unsupported"
    assert trial.engine.goals == []


def test_har3_a_patch_waits_and_only_the_approving_phone_says_yes(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "shampoo")], "It costs Rs 120."]
    waiting = trial.say("what does shampoo cost there")
    assert (waiting.status, waiting.waiting) == ("ask", True)
    assert trial.runtime.waiting_approvals(trial.patch) == []
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    assert (asked.details, asked.receiver, asked.decision) == ("shampoo", "demo shop", "pending")
    yes = asked.model_copy(update={"decision": "yes"})
    assert trial.runtime.handle_approval(trial.patch, yes).status == "refused"
    assert trial.runtime.handle_approval(trial.phone, asked).status == "refused"
    assert trial.tools.calls == []
    done = trial.runtime.handle_approval(trial.phone, yes)
    assert (done.status, done.shown) == ("done", "It costs Rs 120.")
    assert trial.tools.calls == [("demo", "find", "shampoo")]
    assert trial.runtime.handle_approval(trial.phone, yes).status == "failed"


def test_har3_a_no_is_answered_as_refused(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "shampoo")], ""]
    trial.say("शॅम्पू कितीचा आहे", language="mr-IN")
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    no = asked.model_copy(update={"decision": "no"})
    answer = trial.runtime.handle_approval(trial.phone, no)
    assert (answer.status, answer.shown, answer.language) == ("refused", "झाले.", "mr-IN")
    assert answer.lines == ["✗ shampoo"]


def test_har3_an_approving_phone_cannot_ask_for_things(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    assert trial.runtime.handle_request(trial.phone, trial.request("milk is over")).status == (
        "refused"
    )
    assert trial.listed() == []


def test_har3_limits_failures_and_a_job_with_something_left_behind(tmp_path: Path) -> None:
    config = JobConfig(max_rounds=1)
    trial = Trial(tmp_path, config=config)
    trial.engine.script = [[(ADD, "soap")], [(ADD, "milk")]]
    limited = trial.say("keep going forever")
    assert (limited.status, limited.lines) == ("failed", ["✓ soap"])
    assert limited.shown.startswith("I reached a limit.")
    trial.engine.script = []
    trial.engine.fail = None
    trial.engine.script = [[("homie.lists.read", "")], "Here."]
    assert trial.say("read it to me please", request_id="r2").status == "failed"


def test_har3_an_approval_while_stopping_is_answered(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.runtime.stop()
    yes = Approval(
        format="homie.approval/1",
        approval_id="ask-1",
        job_id="j",
        title="t",
        details="d",
        undoable=False,
        expires_at=1,
        decision="yes",
    )
    assert trial.runtime.handle_approval(trial.phone, yes).status == "failed"
    assert replace(settings_for(tmp_path, "off"), port=1).port == 1
    assert isinstance(trial.engine, FakeEngine)

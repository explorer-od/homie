"""Held answers survive socket write failures and never return after erasure (HAR-3, PAT-2)."""

from pathlib import Path

from harness.app.test_engine_support import FIND, HOME, Trial


def _queue_two(trial: Trial) -> None:
    for req_id, text in (("r1", "soap price"), ("r2", "milk price")):
        trial.engine.script = [[(FIND, text)], f"Price for {text}."]
        assert trial.say(text, request_id=req_id).waiting
        [asked] = trial.runtime.waiting_approvals(trial.phone)
        trial.runtime.handle_approval(trial.phone, asked.model_copy(update={"decision": "yes"}))


def test_har3_disconnect_before_first_write(tmp_path: Path) -> None:
    """A write failure before the first held answer sends preserves all held answers in order."""
    trial = Trial(tmp_path)
    _queue_two(trial)

    batch = trial.runtime.held_answers(trial.patch, consume=False)
    assert [a.request_id for a in batch] == ["r1", "r2"]
    # Simulate disconnect before send_str completes (no ack_held called).
    again = trial.runtime.held_answers(trial.patch, consume=False)
    assert [a.request_id for a in again] == ["r1", "r2"]


def test_har3_disconnect_after_one_of_two(tmp_path: Path) -> None:
    """A disconnect after the first write succeeds leaves only the undelivered answer."""
    trial = Trial(tmp_path)
    _queue_two(trial)

    batch = trial.runtime.held_answers(trial.patch, consume=False)
    assert [a.request_id for a in batch] == ["r1", "r2"]
    # First answer delivered and acknowledged; second write fails before ack.
    trial.runtime.desk.ack_held(trial.patch, batch[0].request_id)

    remaining = trial.runtime.held_answers(trial.patch, consume=False)
    assert [a.request_id for a in remaining] == ["r2"]
    trial.runtime.desk.ack_held(trial.patch, remaining[0].request_id)
    assert trial.runtime.held_answers(trial.patch, consume=False) == []


def test_har3_erase_during_failed_delivery(tmp_path: Path) -> None:
    """Erasing a home during a failed delivery leaves nothing held and blocks re-queueing."""
    trial = Trial(tmp_path)
    _queue_two(trial)

    batch = trial.runtime.held_answers(trial.patch, consume=False)
    assert [a.request_id for a in batch] == ["r1", "r2"]
    trial.runtime.front_door.erase_home(HOME)

    assert trial.runtime.held_answers(trial.patch, consume=False) == []
    assert trial.runtime.desk.held(trial.patch) == []

    # A late approval on an already-forgotten home also queues nothing in desk._held.
    late = Trial(tmp_path / "late")
    late.engine.script = [[(FIND, "soap")], "Price."]
    assert late.say("soap price", request_id="r-late").waiting
    [asked] = late.runtime.waiting_approvals(late.phone)
    late.runtime.desk.forget_home(HOME)
    late.runtime.handle_approval(late.phone, asked.model_copy(update={"decision": "yes"}))
    assert late.runtime.desk.held(late.patch) == []

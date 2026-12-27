"""Tests for what a job tells the log: each step, whose request it is, and no words (RUN-1..4)."""

from collections.abc import Callable
from dataclasses import replace

import pytest

from harness.ports.engine import BurstResult
from harness.ports.errors import EngineError, PortTimeoutError
from harness.ports.log import LogLine, record_of
from harness.runner.job_record import Step
from harness.runner.job_types import JobConfig, JobFact
from harness.runner.runner import receipt_for
from harness.runner.test_jobs_support import ADD, FIND, TTL, PricedEngine, World, shop_item

WORD = "zanzibar"  # a private word that no fact may hold
ASKED = receipt_for("home-a", "patch-home-a", "r1")


def _crash(*_args: object, **_more: object) -> BurstResult:
    """An engine whose own code has a bug: it breaks in a way no port promises."""
    raise RuntimeError(WORD)


def _told(world: World, *names: str) -> list[tuple[object, ...]]:
    """Each fact's event, with the named fields it has a value for. The log takes every one."""
    assert world.facts
    for fact in world.facts:
        assert isinstance(fact, JobFact)
        fields = {name: value for name, value in fact.fields.items() if value != ""}
        assert "?" not in record_of(LogLine(0.0, fact.event, "", fields)).values()
    return [
        (fact.event, *(fact.fields[name] for name in names if fact.fields.get(name, "") != ""))
        for fact in world.facts
    ]


def test_run1_each_step_of_a_job_is_told_with_its_request() -> None:
    world = World(replace(JobConfig(), price_in_per_million=500_000.0), engine=PricedEngine())
    world.engine.script = [[(ADD, "soap")], "Done."]
    world.ask()
    assert _told(world, "ability", "verdict", "status", "reason", "saved") == [
        ("gate.decided", ADD, "yes", "allowed"),
        ("ability.ended", ADD, "done", "added", "yes"),
        ("engine.ended", "finished"),
    ]
    assert {fact.receipt for fact in world.facts} == {ASKED}
    used = world.facts[-1].fields
    names = ("rounds", "tokens_in", "tokens_out", "cost", "ms", "profile")
    assert [used[name] for name in names] == [2, 4, 0, 2.0, 0, "1"]


def test_run1_a_yes_and_what_follows_are_told_with_the_request_that_asked() -> None:
    world = World()
    world.engine.script = [[(FIND, "soap")], "Rs 120."]
    world.ask()
    assert _told(world, "verdict", "status") == [
        ("gate.decided", "ask"),
        ("engine.ended", "waiting"),
    ]
    world.facts.clear()
    [asked] = world.jobs.pending("home-a")
    world.jobs.answer("home-a", asked.approval_id, yes=True)
    assert _told(world, "verdict", "status", "saved") == [
        ("gate.decided", "yes"),
        ("ability.ended", "done", "no"),
        ("engine.ended", "finished"),
    ]
    assert {fact.receipt for fact in world.facts} == {ASKED}


def _expire(world: World) -> None:
    world.clock.advance(TTL + 1)


def _change(world: World) -> None:
    world.registry.install("home-a", shop_item(receiver="another shop"))
    world.registry.switch_on("home-a", "demo.shop")


def _remove(world: World) -> None:
    world.present = lambda _home, _patch: False


def _nothing(_world: World) -> None:
    """Leave everything as it was asked."""


@pytest.mark.parametrize(
    ("meanwhile", "reason"),
    [
        (_nothing, "declined"),
        (_remove, "removed_patch"),
        (_expire, "expired"),
        (_change, "changed_item"),
    ],
)
def test_run1_a_step_a_person_did_not_allow_says_why(
    meanwhile: Callable[[World], None], reason: str
) -> None:
    world = World()
    world.engine.script = [[(FIND, WORD)], "No."]
    world.ask()
    [asked] = world.jobs.pending("home-a")
    meanwhile(world)
    world.facts.clear()
    world.jobs.answer("home-a", asked.approval_id, yes=reason != "declined")
    assert _told(world, "ability", "status", "reason")[0] == (
        "ability.ended",
        FIND,
        "refused",
        reason,
    )


def test_run1_a_question_nobody_answered_is_told_once_its_time_is_up() -> None:
    world = World()
    world.engine.script = [[(FIND, WORD)]]
    world.ask()
    _expire(world)
    world.facts.clear()
    assert world.jobs.pending("home-a") == []
    assert _told(world, "ability", "status", "reason") == [
        ("ability.ended", FIND, "refused", "expired")
    ]


@pytest.mark.parametrize(
    ("ability", "value", "told"),
    [
        # An ability the engine made up may hold what was said, so its name is left out.
        (WORD, "x", ("ability.ended", "refused", "not_available")),
        (ADD, "x" * 1501, ("ability.ended", ADD, "refused", "too_long")),
        (ADD, "x" * 201, ("ability.ended", ADD, "refused", "not_an_entry")),
    ],
)
def test_run1_a_step_the_harness_does_not_take_says_why(
    ability: str, value: str, told: tuple[str, ...]
) -> None:
    world = World()
    world.engine.script = [[(ability, value)], "Done."]
    world.ask(text=WORD)
    assert told in _told(world, "ability", "status", "reason")
    assert not any(WORD in line for line in world.lines)


def test_run2_an_engine_that_breaks_or_may_not_run_is_told_with_the_cause() -> None:
    broken = World()
    broken.engine.fail = EngineError(WORD)
    broken.ask()
    late = World()
    late.engine.fail = PortTimeoutError(WORD)
    late.ask()
    poor = World(replace(JobConfig(), day_cost=0.0))
    poor.ask()
    told = [_told(world, "status", "reason", "error") for world in (broken, late, poor)]
    assert told == [
        [("engine.ended", "failed", "EngineError")],
        [("engine.ended", "failed", "PortTimeoutError")],
        [("engine.ended", "refused", "no_budget")],
    ]
    assert not any(WORD in line for line in broken.lines + late.lines)


def test_run2_an_engine_that_crashes_is_told_before_the_request_ends(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    world = World()
    monkeypatch.setattr(world.engine, "burst", _crash)
    with pytest.raises(RuntimeError):
        world.ask()
    assert _told(world, "status", "error") == [("engine.ended", "failed", "RuntimeError")]
    assert not any(WORD in line for line in world.lines)


def test_run3_undo_of_a_job_is_told_with_the_request_that_undoes() -> None:
    world = World(shop=shop_item(effect="changes"))
    world.engine.script = [[(ADD, "soap")], [(FIND, "a table")], "Done."]
    job_id = world.ask().job_id
    [asked] = world.jobs.pending("home-a")
    world.jobs.answer("home-a", asked.approval_id, yes=True)
    world.facts.clear()
    world.jobs.undo("home-a", job_id, request_id="r2")
    assert _told(world, "item", "verdict", "status", "reason", "saved") == [
        ("gate.decided", "demo.col", "yes", "allowed"),
        ("ability.ended", "demo.col", "done", "removed", "yes"),
        ("ability.ended", "demo.shop", "refused", "no_undo", "no"),
    ]
    assert {fact.receipt for fact in world.facts} == {receipt_for("home-a", "patch-home-a", "r2")}


def _stored(world: World, *steps: Step) -> str:
    """A job that a restart cut off after these steps."""
    world.engine.fail = EngineError("stop")
    jobs = world.saved()
    stored = jobs.load("home-a", world.ask().job_id)
    assert stored is not None
    stored.status, stored.steps = "active", list(steps)
    jobs.save(stored)
    world.engine.fail = None
    return stored.job_id


def test_run3_a_step_cut_off_by_a_restart_is_told_as_unknown() -> None:
    world = World(shop=shop_item(leaves="no", receiver=""))
    _stored(world, Step(FIND, "demo.shop", WORD, "running"))
    world.engine.script = [[(FIND, WORD)], "Done."]
    world.facts.clear()
    world.ask()
    assert _told(world, "ability", "status", "reason", "saved") == [
        ("ability.ended", FIND, "uncertain", "cut_off", "unknown"),
        ("engine.ended", "finished"),
    ]


def test_run2_a_step_that_fails_on_a_port_names_the_error() -> None:
    world = World(shop=shop_item(leaves="no", receiver=""))
    world.tools.fail_timeout = True
    world.engine.script = [[(FIND, WORD)], "Done."]
    world.ask()
    assert _told(world, "status", "reason", "error", "saved")[1] == (
        "ability.ended",
        "uncertain",
        "timeout",
        "PortTimeoutError",
        "unknown",
    )
    assert not any(WORD in line for line in world.lines)


def test_run3_a_step_saved_before_a_restart_is_told_as_a_repeat() -> None:
    world = World()
    world.engine.script = [[(ADD, WORD)], "Done."]
    world.ask()
    _stored(world, Step(ADD, "demo.col", WORD, "running", collection="col-a"))
    world.facts.clear()
    world.engine.script = [[(ADD, WORD)], "Done."]
    world.ask()
    assert _told(world, "status", "saved", "repeat")[1] == ("ability.ended", "done", "no", True)


def test_run2_the_time_the_engine_took_is_told_in_milliseconds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    world = World()

    def slow(*_args: object, **_more: object) -> BurstResult:
        world.clock.advance(1.5)
        return BurstResult("limit", rounds=6)

    monkeypatch.setattr(world.engine, "burst", slow)
    world.ask()
    assert _told(world, "status", "rounds", "ms") == [("engine.ended", "limit", 6, 1500)]


def test_run3_a_change_without_a_receipt_is_told_as_not_undone() -> None:
    world = World()
    job_id = _stored(world, Step(ADD, "demo.col", WORD, "done", collection="col-a", changes=True))
    world.facts.clear()
    assert world.jobs.undo("home-a", job_id) == (0, [ADD])
    assert _told(world, "status", "reason") == [("ability.ended", "refused", "no_undo")]
    assert {fact.receipt for fact in world.facts} == {ASKED}

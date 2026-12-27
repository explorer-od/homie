"""Saved jobs: the engine chooses, Homie checks, runs, records, waits and undoes (RUN-1..4)."""

from dataclasses import replace

from harness.gate.gate import Gate
from harness.ports.errors import EngineError
from harness.runner.job_record import Step, dump
from harness.runner.job_types import JobConfig, JobParts
from harness.runner.jobs import Jobs
from harness.runner.runner import Runner
from harness.runner.test_jobs_support import (
    ADD,
    DAY,
    FIND,
    TTL,
    PricedEngine,
    StubbornEngine,
    World,
    lists_item,
    shop_item,
)


def test_run1_the_engine_adds_two_things_and_undo_takes_both_back() -> None:
    world = World()
    world.engine.script = [[(ADD, "shampoo"), (ADD, "soap")], "Added both."]
    done = world.ask()
    assert done.status == "finished"
    assert done.text == "Added both."
    assert [s.status for s in done.steps] == ["done", "done"]
    assert world.listed("home-a") == ["shampoo", "soap"]
    assert world.listed("home-b") == []
    assert world.jobs.last_change("home-a", "patch-home-a") == done.job_id
    assert world.jobs.undo("home-a", done.job_id) == (2, [])
    assert world.listed("home-a") == []
    assert world.jobs.undo("home-a", done.job_id) == (0, [])
    assert world.jobs.undo("home-a", "job-none") == (0, [])


def test_run1_an_offer_is_only_what_the_home_switched_on() -> None:
    world = World()
    world.engine.script = ["ok", "ok"]
    world.ask("r1", "home-a")
    world.ask("r2", "home-b")
    first, second = world.engine.goals
    assert FIND in [o.ability_id for o in first.offers]
    assert FIND not in [o.ability_id for o in second.offers]
    assert {o.ability_id: o.description for o in first.offers}[ADD] == "Add one thing to the list."


def test_run1_an_invented_switched_off_or_too_long_call_never_runs() -> None:
    world = World()
    world.engine.script = [[("demo.made.up", "x"), (FIND, "x"), (ADD, "y" * 1501)], "no"]
    done = world.ask(home="home-b")
    assert done.steps == ()
    assert world.tools.calls == []
    assert world.listed("home-b") == []
    assert world.jobs.last_change("home-b", "patch-home-b") == ""


def test_run1_a_tool_that_leaves_the_home_waits_for_a_yes() -> None:
    world = World()
    world.engine.script = [[(FIND, "shampoo"), (ADD, "soap")], "Found it."]
    waiting = world.ask()
    assert waiting.status == "waiting"
    assert world.tools.calls == []
    assert world.listed("home-a") == []
    [asked] = world.jobs.pending("home-a")
    assert (asked.receiver, asked.details, asked.undoable) == ("demo shop", "shampoo", False)
    assert asked.title == "Demo shop: demo.shop.find"
    assert world.jobs.pending("home-b") == []
    assert world.jobs.answer("home-b", asked.approval_id, yes=True) is None
    done = world.jobs.answer("home-a", asked.approval_id, yes=True)
    assert done is not None
    assert done.status == "finished"
    assert world.tools.calls == [("demo", "find", "shampoo")]
    assert world.jobs.answer("home-a", asked.approval_id, yes=True) is None
    assert world.jobs.pending("home-a") == []


def test_run1_other_requests_go_on_while_one_waits() -> None:
    world = World()
    world.engine.script = [[(FIND, "shampoo")], [(ADD, "milk")], "Added."]
    assert world.ask("r1").status == "waiting"
    assert world.ask("r2").status == "finished"
    assert world.listed("home-a") == ["milk"]
    again = world.ask("r1")
    assert again.status == "waiting"
    assert again.approval_id


def test_run3_after_a_tool_reply_a_change_needs_a_yes() -> None:
    world = World()
    world.engine.script = [[(FIND, "shampoo")], [(ADD, "from the reply")], "x"]
    waiting = world.ask()
    world.jobs.answer("home-a", waiting.approval_id, yes=True)
    assert world.listed("home-a") == []
    [asked] = world.jobs.pending("home-a")
    assert asked.details == "from the reply"


def test_run1_a_no_or_no_answer_means_no() -> None:
    for yes, wait in ((False, 0.0), (True, TTL + 1)):
        world = World()
        world.engine.script = [[(FIND, "shampoo")], "Left it."]
        waiting = world.ask()
        world.clock.advance(wait)
        done = world.jobs.answer("home-a", waiting.approval_id, yes=yes)
        assert done is not None
        assert done.status == "finished"
        assert [s.status for s in done.steps] == ["refused"]
        assert world.tools.calls == []


def test_run1_an_old_request_for_a_yes_is_no_longer_listed() -> None:
    world = World()
    world.engine.script = [[(FIND, "shampoo")]]
    world.ask()
    world.clock.advance(TTL + 1)
    assert world.jobs.pending("home-a") == []


def test_run1_a_tool_changed_after_asking_does_not_run() -> None:
    world = World()
    world.engine.script = [[(FIND, "shampoo")], "Left it."]
    waiting = world.ask()
    changed = shop_item(receiver="another shop")
    world.registry.install("home-a", changed)
    world.registry.switch_on("home-a", changed.id)
    done = world.jobs.answer("home-a", waiting.approval_id, yes=True)
    assert done is not None
    assert done.steps[0].detail == "it changed or was switched off"
    assert world.tools.calls == []


def test_run1_a_job_survives_a_restart_between_asking_and_answering() -> None:
    world = World()
    world.engine.script = [[(FIND, "shampoo")], "Found."]
    waiting = world.ask()
    world.jobs = world.restart()
    done = world.jobs.answer("home-a", waiting.approval_id, yes=True)
    assert done is not None
    assert done.status == "finished"
    assert world.tools.calls == [("demo", "find", "shampoo")]
    assert world.engine.goals[-1].past[0].outcome.status == "done"


def test_run3_an_unclear_tool_call_is_never_repeated() -> None:
    world = World()
    world.engine.script = [[(FIND, "shampoo")], [(FIND, "shampoo")], "Not sure."]
    waiting = world.ask()
    world.tools.fail_timeout = True
    done = world.jobs.answer("home-a", waiting.approval_id, yes=True)
    assert done is not None
    assert [s.status for s in done.steps] == ["uncertain"]
    world.tools.fail_timeout = False
    assert world.tools.calls == []


def test_run3_a_change_outside_that_may_have_happened_is_named_as_not_undone() -> None:
    world = World(shop=shop_item(effect="changes"))
    world.engine.script = [[(FIND, "cart")], "Sent."]
    waiting = world.ask()
    done = world.jobs.answer("home-a", waiting.approval_id, yes=True)
    assert done is not None
    assert world.jobs.undo("home-a", done.job_id) == (0, [FIND])


def test_run3_a_step_cut_off_by_a_restart_is_not_sent_again() -> None:
    world = World(shop=shop_item(leaves="no", receiver="", undo="yes", effect="looks"))
    job = world.saved()
    world.engine.script = [[(FIND, "soap")], "Done."]
    world.engine.fail = EngineError("stop")
    started = world.ask()
    stored = job.load("home-a", started.job_id)
    assert stored is not None
    stored.status = "active"
    stored.text = "words"
    stored.steps = [Step(FIND, "demo.shop", "soap", "running")]
    job.save(stored)
    world.engine.fail = None
    done = world.ask()
    assert done.status == "finished"
    assert [s.status for s in done.steps] == ["uncertain"]
    assert world.tools.calls == []


def test_run3_a_list_step_cut_off_by_a_restart_adds_once() -> None:
    world = World()
    world.engine.fail = EngineError("stop")
    started = world.ask()
    jobs = world.saved()
    stored = jobs.load("home-a", started.job_id)
    assert stored is not None
    stored.status = "active"
    stored.steps = [Step(ADD, "demo.col", "soap", "running", collection="col-a")]
    jobs.save(stored)
    world.engine.fail = None
    world.engine.script = [[(ADD, "soap")], "Added."]
    done = world.ask()
    assert [s.status for s in done.steps] == ["done"]
    assert world.listed("home-a") == ["soap"]


def test_run3_the_same_request_again_does_nothing_more() -> None:
    world = World()
    world.engine.script = [[(ADD, "soap")], "Added."]
    first = world.ask()
    second = world.ask()
    assert second.status == "finished"
    assert second.job_id == first.job_id
    assert len(world.engine.goals) == 1
    assert world.listed("home-a") == ["soap"]


def test_run3_a_repeated_step_in_one_job_is_told_the_first_result() -> None:
    world = World()
    world.engine.script = [[(ADD, "soap"), (ADD, "soap")], "Added."]
    assert [s.status for s in world.ask().steps] == ["done"]
    assert world.listed("home-a") == ["soap"]


def test_run4_a_finished_job_keeps_receipts_and_no_words() -> None:
    world = World()
    world.engine.script = [[(ADD, "secret words")], "Added."]
    done = world.ask(text="more secret words")
    stored = world.saved().load("home-a", done.job_id)
    assert stored is not None
    assert "secret" not in dump(stored)
    assert stored.steps[0].receipt_id
    assert not any("secret" in line for line in world.lines)


def test_run2_an_engine_that_breaks_ends_the_job_as_failed() -> None:
    world = World()
    world.engine.fail = EngineError("no model")
    assert world.ask().status == "failed"


def test_run2_an_engine_that_never_finishes_stops_after_its_rounds() -> None:
    world = World()
    world.engine.script = [[(ADD, "soap")]] * 20
    done = world.ask()
    assert done.status == "limit"
    rounds = JobConfig().max_rounds
    assert len(world.engine.script) == len([[(ADD, "soap")]] * 20) - rounds


def test_run2_a_home_over_its_day_limit_gets_no_more_engine_time() -> None:
    config = replace(
        JobConfig(), day_cost=2.0, price_in_per_million=1_000_000, price_out_per_million=1
    )
    engine = PricedEngine()
    world = World(config, engine=engine)
    engine.script = ["one", "two", "three"]
    assert world.ask("r1").status == "finished"
    assert engine.goals[0].allowance is not None
    assert world.ask("r2").status == "limit"
    assert world.ask("r3", "home-b").status == "finished"
    world.clock.advance(DAY)
    assert world.ask("r4").status == "finished"


def test_run1_nothing_runs_while_a_yes_is_awaited_even_if_the_engine_goes_on() -> None:
    engine = StubbornEngine()
    world = World(engine=engine)
    assert world.ask().status == "waiting"
    assert [o.status for o in engine.told] == ["waiting", "waiting"]
    assert world.listed("home-a") == []
    assert len(world.jobs.pending("home-a")) == 1


def test_run1_something_private_is_refused_at_a_shared_patch() -> None:
    world = World(shop=shop_item(about="person"))
    world.engine.script = [[(FIND, "my mail")], "Use your phone."]
    done = world.ask()
    assert [(s.status, s.detail) for s in done.steps] == [("refused", "private_to_phone")]
    assert world.tools.calls == []
    assert world.jobs.pending("home-a") == []


def test_run1_a_change_with_no_way_back_is_named_as_not_undone() -> None:
    plain = lists_item()
    no_undo = plain.model_copy(update={"abilities": plain.abilities[:2]})
    world = World(lists=no_undo)
    world.engine.script = [[(ADD, "soap")], "Added."]
    done = world.ask()
    assert world.jobs.undo("home-a", done.job_id) == (0, [ADD])
    assert world.listed("home-a") == ["soap"]


def test_run1_a_tool_call_fails_when_no_tools_are_connected() -> None:
    world = World(shop=shop_item(leaves="no", receiver=""))
    runner = Runner(world.records, world.registry, world.clock)
    parts = JobParts(
        world.records,
        world.registry,
        Gate(world.registry, reviewed_tools=world.reviewed_tools),
        runner,
        world.engine,
        world.clock,
    )
    world.jobs = Jobs(parts)
    world.engine.script = [[(FIND, "soap")], "No."]
    assert [(s.status, s.detail) for s in world.ask().steps] == [("failed", "no_tools")]

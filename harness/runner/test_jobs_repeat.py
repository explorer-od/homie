"""Repeats, overlaps and limits of saved jobs (RUN-1, RUN-2, RUN-3)."""

from dataclasses import replace

from harness.ports.engine import BurstResult, FakeEngine, Goal, Perform
from harness.runner.job_types import JobConfig, JobOutcome
from harness.runner.test_jobs_support import ADD, DAY, UNDO, PricedEngine, World

LONG_ID = "r" * 60


class RepeatingEngine(FakeEngine):
    """While it works on a request, the same request arrives again."""

    def __init__(self) -> None:
        super().__init__()
        self.world: World | None = None
        self.second: list[JobOutcome] = []

    def burst(
        self, goal: Goal, perform: Perform, *, max_rounds: int, deadline_s: float
    ) -> BurstResult:
        """Send the same request again from inside the first one."""
        if self.world is not None and not self.second:
            self.second.append(self.world.ask())
        return super().burst(goal, perform, max_rounds=max_rounds, deadline_s=deadline_s)


def test_run3_two_long_request_ids_that_start_alike_are_two_jobs() -> None:
    world = World()
    world.engine.script = [[(ADD, "soap")], "Added.", [(ADD, "milk")], "Added."]
    first = world.ask(f"{LONG_ID}-one")
    second = world.ask(f"{LONG_ID}-two")
    assert first.job_id != second.job_id
    assert world.listed("home-a") == ["soap", "milk"]


def test_run3_the_same_request_while_it_is_worked_on_does_not_run_twice() -> None:
    engine = RepeatingEngine()
    world = World(engine=engine)
    engine.world = world
    engine.script = [[(ADD, "soap")], "Added."]
    assert world.ask().status == "finished"
    assert [o.status for o in engine.second] == ["busy"]
    assert len(engine.goals) == 1
    assert world.listed("home-a") == ["soap"]


def test_run1_the_engine_is_not_offered_undo_and_cannot_call_it() -> None:
    world = World()
    world.engine.script = [[(UNDO, "")], "No."]
    assert world.ask().steps == ()
    assert UNDO not in [o.ability_id for o in world.engine.goals[0].offers]


def test_run1_an_empty_or_too_long_list_entry_never_runs() -> None:
    world = World()
    world.engine.script = [[(ADD, "  "), (ADD, "s" * 201)], "No."]
    assert [s.status for s in world.ask().steps] == ["refused", "refused"]
    assert world.listed("home-a") == []


def test_run1_a_later_change_takes_over_what_undo_means() -> None:
    world = World()
    world.engine.script = [[(ADD, "soap")], "Added."]
    done = world.ask()
    assert world.jobs.last_change("home-a", "patch-home-a") == done.job_id
    world.jobs.forget_last("home-a", "patch-home-a")
    assert world.jobs.last_change("home-a", "patch-home-a") == ""


def test_run2_the_total_cost_limit_holds_across_days_and_homes() -> None:
    config = replace(
        JobConfig(), total_cost=2.0, price_in_per_million=1_000_000, price_out_per_million=1
    )
    engine = PricedEngine()
    world = World(config, engine=engine)
    engine.script = ["one", "two"]
    assert world.ask("r1").status == "finished"
    assert not world.saved().reserve_total(1.0, 2.0)
    world.clock.advance(DAY)
    assert world.ask("r2", "home-b").status == "limit"

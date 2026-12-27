"""Jobs under crashes, expiry, shared budgets and two callers at once (RUN-1..4)."""

import contextlib
import threading
from collections.abc import Callable
from dataclasses import replace
from functools import partial

from harness.ports.engine import BurstResult, FakeEngine, Goal, Perform
from harness.ports.errors import EngineError, PortTimeoutError, StorageError
from harness.ports.storage import FakeStore
from harness.runner.job_record import Step
from harness.runner.job_types import JobConfig, JobOutcome
from harness.runner.test_jobs_support import FIND, TTL, PricedEngine, World, shop_item

WAIT_S = 5.0
USED = 5
BLOCKED_S = 0.2


class CrashingStore(FakeStore):
    """A store that stops accepting writes after a set number, as a crash would."""

    writes_left: int | None = None

    def _guard(self, deadline_s: float, *, writing: bool = False) -> None:
        if writing and self.writes_left is not None:
            if self.writes_left == 0:
                raise StorageError("crash")
            self.writes_left -= 1
        super()._guard(deadline_s, writing=writing)


class HeldEngine(FakeEngine):
    """An engine whose first burst stays open until the test lets it go."""

    def __init__(self) -> None:
        super().__init__()
        self.entered = threading.Event()
        self.release = threading.Event()

    def burst(
        self, goal: Goal, perform: Perform, *, max_rounds: int, deadline_s: float
    ) -> BurstResult:
        """Play the script, then wait."""
        result = super().burst(goal, perform, max_rounds=max_rounds, deadline_s=deadline_s)
        if len(self.goals) == 1:
            self.entered.set()
            self.release.wait(WAIT_S)
        return result


def _crash(store: CrashingStore, after: int, work: Callable[[], object]) -> None:
    store.writes_left = after
    with contextlib.suppress(StorageError):
        work()
    store.writes_left = None


def _listed(world: World) -> list[str]:
    return [asked.approval_id for asked in world.jobs.pending("home-a")]


def test_run3_a_restored_change_is_settled_before_anyone_is_asked() -> None:
    world = World(shop=shop_item(effect="changes", undo="no"))
    world.engine.fail = EngineError("stop")
    started = world.ask()
    stored = world.saved().load("home-a", started.job_id)
    assert stored is not None
    stored.status, stored.text = "active", "words"
    stored.steps = [Step(FIND, "demo.shop", "soap", "running")]
    world.saved().save(stored)
    world.engine.fail = None
    world.engine.script = [[(FIND, "soap")], "Not sure."]
    done = world.ask()
    assert done.approval_id == ""
    assert [s.status for s in done.steps] == ["uncertain"]
    assert world.tools.calls == []


def test_run3_a_crash_while_asking_leaves_no_job_nobody_can_answer() -> None:
    for after in range(8):
        store = CrashingStore()
        world = World(store=store)
        world.engine.script = [[(FIND, "soap")], [(FIND, "soap")]]
        _crash(store, after, world.ask)
        world.jobs = world.restart()
        again = world.ask()
        assert again.status != "waiting" or again.approval_id in _listed(world), after


def test_run3_a_crash_while_taking_a_yes_leaves_no_job_nobody_can_answer() -> None:
    for after in range(8):
        store = CrashingStore()
        world = World(store=store)
        world.engine.script = [[(FIND, "soap")], [(FIND, "soap")], "Done.", "Done."]
        asked = world.ask()
        _crash(store, after, partial(world.jobs.answer, "home-a", asked.approval_id, yes=True))
        world.jobs = world.restart()
        again = world.ask()
        assert again.status != "waiting" or again.approval_id in _listed(world), after
        assert len(world.tools.calls) <= 1, after


def test_run1_an_unanswered_job_is_closed_once_its_time_is_up() -> None:
    world = World()
    world.engine.script = [[(FIND, "soap")]]
    world.ask()
    world.clock.advance(TTL + 1)
    world.jobs = world.restart()
    done = world.ask()
    assert done.status == "finished"
    assert [(s.status, s.detail) for s in done.steps] == [("refused", "expired")]


def test_run1_a_tool_cannot_promise_an_undo_homie_does_not_have() -> None:
    world = World(shop=shop_item(effect="changes", undo="yes"))
    world.engine.script = [[(FIND, "soap")]]
    world.ask()
    [asked] = world.jobs.pending("home-a")
    assert asked.undoable is False


def test_run3_long_request_ids_stay_apart_and_out_of_the_log() -> None:
    world = World()
    world.engine.script = ["a", "b"]
    jobs = [world.ask("private-marker-" + "x" * 49 + last).job_id for last in "ab"]
    assert jobs[0] != jobs[1]
    assert len(world.engine.goals) == len(jobs)
    assert not any("private-marker" in line for line in world.lines)


def test_run2_what_a_broken_burst_used_is_still_charged() -> None:
    config = replace(JobConfig(), price_in_per_million=1_000_000)
    world = World(config)
    world.engine.fail = EngineError("cut off", input_tokens=USED)
    world.ask()
    assert world.saved().spent("home-a", 0)[0] == USED


def test_run2_two_jobs_cannot_both_take_the_last_of_the_day() -> None:
    engine = HeldEngine()
    engine.script = ["a", "b"]
    world = World(replace(JobConfig(), job_cost=10, day_cost=10), engine=engine)
    first = threading.Thread(target=world.ask, args=("r1",))
    first.start()
    assert engine.entered.wait(WAIT_S)
    second: list[JobOutcome] = []
    other = threading.Thread(target=lambda: second.append(world.ask("r2")))
    other.start()
    other.join(BLOCKED_S)
    engine.release.set()
    other.join(WAIT_S)
    first.join(WAIT_S)
    assert [outcome.status for outcome in second] == ["limit"]
    assert len(engine.goals) == 1


def test_run3_the_same_request_twice_at_once_reaches_the_engine_once() -> None:
    engine = HeldEngine()
    engine.script = ["a", "b"]
    world = World(engine=engine)
    first = threading.Thread(target=world.ask)
    first.start()
    assert engine.entered.wait(WAIT_S)
    second = threading.Thread(target=world.ask)
    second.start()
    second.join(BLOCKED_S)
    engine.release.set()
    second.join(WAIT_S)
    first.join(WAIT_S)
    assert len(engine.goals) == 1


def test_run1_a_yes_that_comes_while_the_engine_is_working_is_not_lost() -> None:
    engine = HeldEngine()
    engine.script = [[(FIND, "soap")], "Found."]
    world = World(engine=engine)
    first = threading.Thread(target=world.ask)
    first.start()
    assert engine.entered.wait(WAIT_S)
    [asked] = world.jobs.pending("home-a")
    answer = threading.Thread(
        target=world.jobs.answer, args=("home-a", asked.approval_id), kwargs={"yes": True}
    )
    answer.start()
    answer.join(BLOCKED_S)
    engine.release.set()
    answer.join(WAIT_S)
    first.join(WAIT_S)
    assert world.tools.calls == [("demo", "find", "soap")]
    assert world.jobs.pending("home-a") == []
    assert world.ask().status == "finished"


def test_run2_a_job_at_its_own_limit_gets_no_more_bursts() -> None:
    config = replace(JobConfig(approval_ttl_s=TTL), job_cost=2, price_in_per_million=1_000_000)
    engine = PricedEngine()
    engine.script = [[(FIND, "soap")], "More."]
    world = World(config, engine=engine)
    asked = world.ask()
    done = world.jobs.answer("home-a", asked.approval_id, yes=True)
    assert done is not None
    assert done.status == "limit"
    assert len(engine.goals) == 1
    assert engine.goals[0].allowance is not None


def test_run1_an_answer_to_something_no_longer_waiting_is_ignored() -> None:
    world = World()
    world.engine.script = [[(FIND, "soap")]]
    asked = world.ask()
    stored = world.saved().load("home-a", asked.job_id)
    assert stored is not None
    stored.status, stored.waiting = "finished", None
    world.saved().save(stored)
    assert world.jobs.answer("home-a", asked.approval_id, yes=True) is None
    assert world.tools.calls == []


def test_run2_a_bursts_share_is_written_down_before_it_runs() -> None:
    engine = HeldEngine()
    engine.script = ["a"]
    world = World(engine=engine)
    first = threading.Thread(target=world.ask)
    first.start()
    assert engine.entered.wait(WAIT_S)
    cost, seconds = world.saved().spent("home-a", 0)
    engine.release.set()
    first.join(WAIT_S)
    assert cost == JobConfig().job_cost
    assert seconds == JobConfig().burst_deadline_s
    assert world.saved().spent("home-a", 0) == (0, 0)


def test_run2_what_a_late_burst_used_is_still_charged() -> None:
    config = replace(JobConfig(), price_in_per_million=1_000_000)
    world = World(config)
    world.engine.fail = PortTimeoutError("late", input_tokens=USED)
    world.ask()
    assert world.saved().spent("home-a", 0)[0] == USED

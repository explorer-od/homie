"""Pre-call spending allowance, cross-instance CAS and crash-recovery tests (RUN-2, R12)."""

import threading
from dataclasses import replace

import pytest

from harness.ports.engine import Allowance, BurstResult, FakeEngine, Goal, Perform
from harness.ports.errors import PortTimeoutError
from harness.ports.storage import FakeStore, PutIfRequest
from harness.runner.job_types import JobConfig, JobOutcome, JobRequest
from harness.runner.test_jobs_support import ADD, PricedEngine, World

DEAR = 1_000_000
HALF = 500_000
ROOM = 50_000
TIGHT = replace(JobConfig(), job_cost=1, price_in_per_million=DEAR)


def test_run2_output_room_is_what_is_left_after_input() -> None:
    allowance = Allowance(1.0, 1.0, 10.0)
    assert allowance.output_room(0, 0, HALF) == ROOM
    assert allowance.output_room(HALF, ROOM, 1) == 0
    assert Allowance(1.0, 1.0, 0.0).output_room(0, 0, 10) is None
    assert Allowance(1.0, 1.0, 0.0).output_room(0, 0, HALF * 4) == 0


def test_run2_a_turn_that_would_pass_the_job_limit_is_not_run() -> None:
    engine = FakeEngine()
    engine.turn_tokens = (2, 0)
    engine.script = ["Done."]
    world = World(TIGHT, engine=engine)

    assert world.ask().status == "limit"
    assert world.saved().spent("home-a", 0)[0] == 0


@pytest.mark.parametrize("limit", ["job_cost", "day_cost", "total_cost"])
def test_run2_a_burst_stops_before_the_turn_that_would_go_over(limit: str) -> None:
    engine = FakeEngine()
    engine.turn_tokens = (1, 0)
    engine.script = [[(ADD, "soap")], [(ADD, "salt")], "Done."]
    config = replace(JobConfig(), price_in_per_million=DEAR, **{limit: 1})
    world = World(config, engine=engine)

    assert world.ask().status == "limit"
    assert world.listed("home-a") == ["soap"]
    assert world.saved().spent("home-a", 0)[0] == 1


def test_run2_first_burst_exceeds_remaining_cost() -> None:
    """A burst whose first turn exceeds the remaining allowance stops before side effects."""
    engine = PricedEngine()
    engine.script = [[(ADD, "soap")], "done"]
    config = JobConfig(job_cost=1, day_cost=1, price_in_per_million=DEAR)
    world = World(config=config, engine=engine)

    outcome = world.ask()

    assert outcome.status == "limit"
    assert world.saved().spent("home-a", 0) == (0.0, 0.0)
    assert world.listed("home-a") == []


@pytest.mark.parametrize("limit", ["job_cost", "day_cost", "total_cost"])
def test_run2_one_token_left_two_token_answer_and_exact_fit(limit: str) -> None:
    """Output tokens exceeding remaining room stop before callbacks; exact fit finishes."""
    over_engine = FakeEngine()
    over_engine.turn_tokens = (0, 2)
    over_engine.script = [[(ADD, "soap")], "done"]
    over_cfg = replace(JobConfig(), price_out_per_million=DEAR, **{limit: 1})
    over_world = World(config=over_cfg, engine=over_engine)
    assert over_world.ask().status == "limit"
    assert over_world.saved().spent("home-a", 0) == (0.0, 0.0)
    assert over_world.saved().total_cost() == 0.0
    assert over_world.listed("home-a") == []

    exact_engine = FakeEngine()
    exact_engine.turn_tokens = (0, 1)
    exact_engine.script = ["done"]
    exact_cfg = replace(JobConfig(), price_out_per_million=DEAR, **{limit: 1})
    exact_world = World(config=exact_cfg, engine=exact_engine)
    assert exact_world.ask().status == "finished"
    assert exact_world.saved().spent("home-a", 0) == (1.0, 0.0)
    assert exact_world.saved().total_cost() == 1.0


class _BarrierStore(FakeStore):
    """Synchronises two independent runners right before their day-spend CAS write."""

    def __init__(self, parties: int) -> None:
        super().__init__()
        self._barrier = threading.Barrier(parties)
        self._tripped = False
        self._gate = threading.Lock()

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        if request.namespace == "job_spent" and request.expected is None:
            with self._gate:
                should_wait = not self._tripped
            if should_wait:
                self._barrier.wait(timeout=2.0)
                with self._gate:
                    self._tripped = True
        return super().put_kv_if(home_id, request, deadline_s=deadline_s)


def test_run2_last_credit_two_runner_instances() -> None:
    """Two independent Jobs runners sharing storage cannot both spend the last credit."""
    store = _BarrierStore(parties=2)
    config = JobConfig(job_cost=1, day_cost=1, price_out_per_million=DEAR)
    engine_a = FakeEngine()
    engine_a.turn_tokens = (0, 1)
    engine_a.script = ["done-a"]
    engine_b = FakeEngine()
    engine_b.turn_tokens = (0, 1)
    engine_b.script = ["done-b"]

    world_a = World(config=config, engine=engine_a, store=store)
    world_b = World(config=config, engine=engine_b, store=store)
    outcomes: list[JobOutcome] = []
    lock = threading.Lock()

    def run(w: World, req_id: str) -> None:
        res = w.jobs.start(JobRequest("home-a", "patch-a", ("mic",), req_id, "en", "hi"))
        with lock:
            outcomes.append(res)

    t1 = threading.Thread(target=run, args=(world_a, "req-1"))
    t2 = threading.Thread(target=run, args=(world_b, "req-2"))
    t1.start()
    t2.start()
    t1.join(timeout=5.0)
    t2.join(timeout=5.0)

    assert sorted(o.status for o in outcomes) == ["finished", "limit"]
    assert world_a.saved().spent("home-a", 0)[0] <= 1.0


class _CrashOnSpentStore(FakeStore):
    """Simulates a crash right after saving job.cost and before writing job_spent."""

    def __init__(self) -> None:
        super().__init__()
        self.fail_once = True

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        if request.namespace == "job_spent" and self.fail_once:
            self.fail_once = False
            raise RuntimeError("simulated crash between job save and reserve_day")
        return super().put_kv_if(home_id, request, deadline_s=deadline_s)


def test_run2_restart_between_reserve_and_job_save() -> None:
    """A crash between saving job.cost and reserving day spend preserves the job cap."""
    store = _CrashOnSpentStore()
    engine = FakeEngine()
    engine.turn_tokens = (0, 1)
    engine.script = ["done"]
    config = JobConfig(job_cost=1, day_cost=5, price_out_per_million=DEAR)
    world = World(config=config, engine=engine, store=store)

    with pytest.raises(RuntimeError, match="simulated crash"):
        world.ask("req-crash")

    restarted = world.restart()
    outcome = restarted.start(
        JobRequest("home-a", "patch-home-a", ("mic",), "req-crash", "en", "words")
    )
    assert outcome.status == "limit"
    assert world.saved().spent("home-a", 0) == (0.0, 0.0)


class _ContendedSettleStore(FakeStore):
    """Fails the first CAS once per key so reserve_total and add_spent exercise retries."""

    def __init__(self) -> None:
        super().__init__()
        self.clashed: set[str] = set()

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        tag = f"{home_id}:{request.key}:{request.expected is None}"
        if (
            request.namespace == "job_spent"
            and tag not in self.clashed
            and (request.key == "total" or request.expected is not None)
        ):
            self.clashed.add(tag)
            return False
        return super().put_kv_if(home_id, request, deadline_s=deadline_s)


def test_run2_settle_retries_on_concurrent_day_spend_update() -> None:
    """Contended reserve_total and settle CAS retry cleanly and record exact spend."""
    store = _ContendedSettleStore()
    engine = FakeEngine()
    engine.turn_tokens = (0, 1)
    engine.script = ["done"]
    config = JobConfig(job_cost=2, day_cost=5, total_cost=5, price_out_per_million=DEAR)
    world = World(config=config, engine=engine, store=store)

    assert world.ask("req-settle").status == "finished"
    assert world.saved().spent("home-a", 0) == (1.0, 0.0)
    assert world.saved().total_cost() == 1.0
    assert not world.saved().reserve_day("home-a", 0, (10.0, 0.0), (5.0, 60.0))
    assert not world.saved().reserve_total(10.0, 5.0)


class _UnknownUsageEngine(FakeEngine):
    """Returns or raises an unknown-usage result to test conservative hold retention."""

    def __init__(self, *, timeout: bool = False) -> None:
        super().__init__()
        self._timeout = timeout

    def burst(
        self, goal: Goal, perform: Perform, *, max_rounds: int, deadline_s: float
    ) -> BurstResult:
        del goal, perform, max_rounds, deadline_s
        if self._timeout:
            raise PortTimeoutError("late", input_tokens=7, output_tokens=3, usage_unknown=True)
        return BurstResult("limit", "", 1, 7, 3, usage_unknown=True)


def test_run2_unknown_usage_and_timeout_retain_conservative_hold() -> None:
    """Unknown usage never refunds the reserved hold to zero, across restart and two homes."""
    hold_cap = 2.0
    cfg = JobConfig(
        job_cost=hold_cap,
        day_cost=5.0,
        total_cost=5.0,
        price_in_per_million=100.0,
        price_out_per_million=100.0,
    )
    w1 = World(config=cfg, engine=_UnknownUsageEngine())
    assert w1.ask("req-unk", home="home-a").status == "limit"
    assert (
        w1.restart().start(JobRequest("home-b", "p-b", ("mic",), "r-b", "en", "hi")).status
        == "limit"
    )
    assert w1.saved().spent("home-a", 0)[0] == hold_cap
    assert w1.saved().spent("home-b", 0)[0] == hold_cap
    assert w1.saved().total_cost() == hold_cap * 2

    w2 = World(config=cfg, engine=_UnknownUsageEngine(timeout=True))
    assert w2.ask("req-late").status == "failed"
    assert w2.saved().spent("home-a", 0)[0] == hold_cap
    assert w2.saved().total_cost() == hold_cap


def test_run2_trial_last_credit() -> None:
    """A burst that would overrun the last remaining trial credit stops with zero spend."""
    engine = FakeEngine()
    engine.turn_tokens = (2, 0)
    engine.script = [[(ADD, "soap")], "done"]
    config = JobConfig(
        job_cost=1.0,
        day_cost=1.0,
        total_cost=1.0,
        price_in_per_million=float(DEAR),
        price_out_per_million=float(DEAR),
    )
    world = World(config=config, engine=engine)
    assert world.ask("req-last").status == "limit"
    assert world.saved().spent("home-a", 0) == (0.0, 0.0)
    assert world.saved().total_cost() == 0.0
    assert world.listed("home-a") == []

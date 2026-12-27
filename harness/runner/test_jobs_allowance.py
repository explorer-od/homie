"""One burst cannot spend more than the job or the day has left (RUN-2)."""

from dataclasses import replace

import pytest

from harness.ports.engine import Allowance, FakeEngine
from harness.runner.job_types import JobConfig
from harness.runner.test_jobs_support import ADD, World

DEAR = 1_000_000  # one token costs one unit
HALF = 500_000
ROOM = 50_000  # what half a unit buys at ten a million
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


@pytest.mark.parametrize("limit", ["job_cost", "day_cost"])
def test_run2_a_burst_stops_before_the_turn_that_would_go_over(limit: str) -> None:
    engine = FakeEngine()
    engine.turn_tokens = (1, 0)
    engine.script = [[(ADD, "soap")], [(ADD, "salt")], "Done."]
    config = replace(JobConfig(), price_in_per_million=DEAR, **{limit: 1})
    world = World(config, engine=engine)

    assert world.ask().status == "limit"
    assert world.listed("home-a") == ["soap"]
    assert world.saved().spent("home-a", 0)[0] == 1

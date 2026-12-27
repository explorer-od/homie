"""What a resend, a restart and "undo" find after a job went wrong (RUN-2, RUN-3, R10)."""

import contextlib
from dataclasses import replace
from functools import partial

from harness.ports.engine import BurstResult, FakeEngine, Goal, Perform
from harness.ports.errors import EngineError, StorageError
from harness.runner.job_record import JobStore
from harness.runner.job_types import JobConfig
from harness.runner.test_jobs_recovery import CrashingStore
from harness.runner.test_jobs_support import ADD, FIND, World, shop_item

PATCH = "patch-home-a"
WRITES = 16
SHARE = 3


class LookingEngine(FakeEngine):
    """An engine that reads what the job is charged while its burst is open."""

    charged: float = 0.0
    store: JobStore | None = None

    def burst(
        self, goal: Goal, perform: Perform, *, max_rounds: int, deadline_s: float
    ) -> BurstResult:
        """Note the saved cost, then play the script."""
        assert self.store is not None
        for job_id in self.ids:
            job = self.store.load("home-a", job_id)
            self.charged = 0.0 if job is None else job.cost
        return super().burst(goal, perform, max_rounds=max_rounds, deadline_s=deadline_s)

    ids: tuple[str, ...] = ()


def test_gate2_an_outside_change_that_claims_an_undo_still_waits_for_a_yes() -> None:
    world = World(shop=shop_item(effect="changes", undo="yes", leaves="no", receiver=""))
    world.engine.script = [[(FIND, "soap")]]

    assert world.ask().status == "waiting"
    assert world.tools.calls == []


def test_run2_a_job_is_charged_its_share_before_the_burst_runs() -> None:
    engine = LookingEngine()
    world = World(replace(JobConfig(), job_cost=SHARE), engine=engine)
    engine.store = world.saved()
    first = world.ask()
    engine.ids = (first.job_id,)
    stored = world.saved().load("home-a", first.job_id)
    assert stored is not None
    stored.status = "active"
    world.saved().save(stored)

    world.ask()

    assert engine.charged == SHARE


def test_run3_a_failed_request_sent_again_is_still_failed() -> None:
    world = World()
    world.engine.fail = EngineError("broken")
    assert world.ask().status == "failed"

    assert world.ask().status == "failed"


def test_run1_undo_after_an_unclear_change_leaves_the_older_entry_alone() -> None:
    world = World(shop=shop_item(effect="changes", undo="no"))
    world.engine.script = [[(ADD, "shampoo")], "Added.", [(FIND, "soap")], "Not sure."]
    world.ask("r1")
    asked = world.ask("r2")
    world.tools.fail_timeout = True
    world.jobs.answer("home-a", asked.approval_id, yes=True)

    last = world.jobs.last_change("home-a", PATCH)

    assert last == asked.job_id
    assert world.jobs.undo("home-a", last) == (0, [FIND])
    assert world.listed("home-a") == ["shampoo"]


def test_run3_an_addition_cut_off_at_any_write_can_still_be_taken_back() -> None:
    for after in range(WRITES):
        store = CrashingStore()
        world = World(store=store)
        world.engine.script = [[(ADD, "soap")], "Added."]
        store.writes_left = after
        with contextlib.suppress(StorageError):
            partial(world.ask, "r1")()
        store.writes_left = None
        world.jobs = world.restart()

        last = world.jobs.last_change("home-a", PATCH)
        if last:
            world.jobs.undo("home-a", last)

        assert world.listed("home-a") == [], after


def test_run1_a_change_that_did_not_happen_leaves_the_last_one_undoable() -> None:
    world = World()
    world.engine.script = [[(ADD, "soap")], "Added.", [(ADD, "soap")], "Already there."]
    first = world.ask("r1")
    world.ask("r2")

    assert world.jobs.last_change("home-a", PATCH) == first.job_id

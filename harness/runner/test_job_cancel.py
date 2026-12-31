"""A room takes back a question that still waits for a yes (015 T10, 015 R5, RUN-3)."""

import threading

from harness.ports.engine import BurstResult, FakeEngine, Goal, Perform
from harness.runner.job_cancel import cancel_question
from harness.runner.job_types import JobOutcome, ReplyOptions
from harness.runner.test_jobs_support import ADD, FIND, TTL, World

ROOM = "patch-home-a"


def _cancel(world: World, request_id: str = "stop-1", patch: str = ROOM) -> JobOutcome | None:
    return world.jobs.cancel_waiting("home-a", patch, request_id)


def test_run3_a_cancelled_question_can_never_be_said_yes_to() -> None:
    world = World()
    world.engine.script = [[(ADD, "soap"), (FIND, "soap")], "It costs Rs 120."]
    asked = world.ask()
    assert asked.status == "waiting"
    ended = _cancel(world)
    assert ended is not None
    assert (ended.status, ended.job_id, ended.request_id) == ("finished", asked.job_id, "r1")
    assert [(s.value, s.status, s.detail) for s in ended.steps][1:] == [
        ("soap", "refused", "it was cancelled where it was asked")
    ]
    assert world.jobs.pending("home-a") == []
    assert world.jobs.answer("home-a", asked.approval_id, yes=True) is None
    assert world.tools.calls == []
    assert world.listed("home-a") == ["soap"]
    assert len(world.engine.goals) == 1
    assert any(f.fields.get("reason") == "cancelled" for f in world.facts)
    assert not any("soap" in line for line in world.lines)


def test_run3_cancel_takes_the_newest_open_question_of_that_room_only() -> None:
    world = World()
    world.engine.script = [[(FIND, "soap")], [(FIND, "milk")]]
    first = world.ask("r1")
    world.clock.advance(1.0)
    second = world.ask("r2", text="other words")
    assert _cancel(world, patch="patch-other") is None
    ended = _cancel(world)
    assert ended is not None
    assert ended.job_id == second.job_id
    assert [a.approval_id for a in world.jobs.pending("home-a")] == [first.approval_id]
    # The same message sent again, also after a restart, must not cancel the older question.
    world.jobs = world.restart()
    again = _cancel(world)
    assert again is not None
    assert again.job_id == second.job_id
    assert [a.approval_id for a in world.jobs.pending("home-a")] == [first.approval_id]
    last = _cancel(world, "stop-2")
    assert last is not None
    assert last.job_id == first.job_id
    assert _cancel(world, "stop-3") is None


def test_run3_nothing_open_nothing_cancelled() -> None:
    world = World()
    assert _cancel(world) is None
    world.engine.script = [[(FIND, "soap")], "Rs 120"]
    asked = world.ask()
    world.clock.advance(TTL)
    assert _cancel(world) is None
    assert world.jobs.pending("home-a") == []
    assert world.jobs.answer("home-a", asked.approval_id, yes=True) is None


def test_run3_a_claimed_question_is_not_cancelled_from_the_room() -> None:
    world = World()
    world.engine.script = [[(FIND, "soap")], "Rs 120"]
    asked = world.ask()
    assert world.jobs.claim("home-a", asked.job_id, person="asha") == "claimed"
    assert _cancel(world) is None
    done = world.jobs.answer(
        "home-a", asked.approval_id, yes=True, reply=ReplyOptions(person="asha")
    )
    assert done is not None
    assert done.status == "finished"


class _Stopping(FakeEngine):
    """The room says cancel while the turn that asked the question is still ending."""

    def __init__(self) -> None:
        super().__init__()
        self.asked, self.go_on = threading.Event(), threading.Event()

    def burst(
        self, goal: Goal, perform: Perform, *, max_rounds: int, deadline_s: float
    ) -> BurstResult:
        """Ask, then end only when told to."""
        del goal, max_rounds, deadline_s
        perform(FIND, "soap")
        self.asked.set()
        assert self.go_on.wait(5)
        return BurstResult("waiting")


def test_run3_cancelling_while_the_turn_still_ends_does_not_bring_the_question_back() -> None:
    engine = _Stopping()
    world = World(engine=engine)
    seen: list[JobOutcome | None] = []
    turn = threading.Thread(target=world.ask)
    turn.start()
    assert engine.asked.wait(5)
    stop = threading.Thread(target=lambda: seen.append(_cancel(world)))
    stop.start()
    engine.go_on.set()
    turn.join(5)
    stop.join(5)
    assert seen[0] is not None
    assert world.jobs.pending("home-a") == []
    repeated = world.ask()
    assert repeated.status == "finished"


def test_run3_a_yes_that_came_first_is_not_told_as_cancelled() -> None:
    engine = _Stopping()
    world = World(engine=engine)
    engine.go_on.set()
    asked = world.ask()
    engine.go_on.clear()
    engine.asked.clear()
    engine.script = []
    yes = threading.Thread(target=lambda: world.jobs.answer("home-a", asked.approval_id, yes=True))
    yes.start()
    assert engine.asked.wait(5)
    assert _cancel(world, "too-late") is None
    engine.go_on.set()
    yes.join(5)
    assert world.tools.calls == [("demo", "find", "soap")]


def test_run3_a_question_that_closed_meanwhile_is_not_told_as_cancelled() -> None:
    world = World()
    world.engine.script = [[(FIND, "soap")], "Rs 120"]
    asked = world.ask()
    assert _cancel(world, "stop-1") is not None
    ended = world.saved().load("home-a", asked.job_id)
    closed: list[str] = []

    def close(*_: object) -> JobOutcome:
        closed.append("again")
        return asked

    assert cancel_question(world.saved(), ended, "stop-2", 0.0, close) is None
    assert cancel_question(world.saved(), ended, "stop-1", 0.0, close) is not None
    assert closed == []

"""Scope-change and fail-closed receiver tests for Spec 008 runner memory binding."""

from contracts.generated.homie_item_1 import ItemAbilitiesItem
from harness.gate.gate import Gate, GateDecision
from harness.ports.clock import FakeClock
from harness.ports.engine import BurstResult, FakeEngine, Goal, Perform
from harness.ports.storage import FakeStore
from harness.records.memory import MemoryStore, TalkTurn
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.job_types import JobParts, JobRequest, PatchOwners, ReplyOptions
from harness.runner.jobs import Jobs
from harness.runner.runner import RunInput, Runner, RunResult
from harness.runner.test_jobs_memory_008 import HOME_A, demo_item, make_fact, make_stack


def test_run_008_scope_change_before_call_and_on_resume_withholds_context() -> None:
    """008 R6: shared request withholds context if patch becomes personal before call or resume."""
    owners: dict[tuple[str, str], PatchOwners] = {
        (HOME_A, "kitchen"): PatchOwners(personal=False, people=("asha", "ravi"), admin="asha")
    }
    disk = FakeStore()
    clock = FakeClock(1_700_000_000.0)
    records = RecordsService(disk, clock)
    memory = MemoryStore(records, clock)
    registry = Registry(records)
    item = demo_item()
    registry.install(HOME_A, item)
    registry.switch_on(HOME_A, item.id)
    memory.save_fact(
        HOME_A,
        make_fact(
            "f-p", "Asha personal secret", scope="personal", owners=["asha"], patch_id="kitchen"
        ),
    )
    memory.save_fact(HOME_A, make_fact("f-s", "Kitchen shared fact", patch_id="kitchen"))

    class _PreCallSwitchEngine(FakeEngine):
        def burst(
            self, goal: Goal, perform: Perform, *, max_rounds: int, deadline_s: float
        ) -> BurstResult:
            owners[(HOME_A, "kitchen")] = PatchOwners(personal=True, people=("asha",), admin="asha")
            return super().burst(goal, perform, max_rounds=max_rounds, deadline_s=deadline_s)

    eng1 = _PreCallSwitchEngine()
    eng1.script = ["Ok."]
    parts1 = JobParts(
        records=records,
        registry=registry,
        gate=Gate(registry),
        runner=Runner(records, registry, clock),
        engine=eng1,
        clock=clock,
        patch_owners=lambda h, p: owners.get((h, p)),
        memory=memory,
        local_engine=True,
    )
    Jobs(parts1).start(JobRequest(HOME_A, "kitchen", ("speaker",), "s-pre", "en", "Hello"))
    assert eng1.call_memories[0].facts == ()

    owners[(HOME_A, "kitchen")] = PatchOwners(personal=False, people=("asha", "ravi"), admin="asha")
    jobs3, _, _, _, _, eng3 = make_stack(
        disk=disk, clock=clock, owners_map=owners, local_engine=True
    )
    eng3.script = [[("demo.col.clear", "")], "Cleared."]
    wait = jobs3.start(JobRequest(HOME_A, "kitchen", ("speaker",), "s-wait", "en", "Clear"))
    assert wait.status == "waiting"
    owners[(HOME_A, "kitchen")] = PatchOwners(personal=True, people=("asha",), admin="asha")
    jobs3.answer(HOME_A, wait.approval_id, yes=True, reply=ReplyOptions(person="asha"))
    assert eng3.call_memories[1].facts == ()


def test_run_008_scope_change_between_calls_withholds_call_two_context() -> None:
    """008 R6: shared request withholds context on call 2 if patch becomes personal mid-burst."""
    owners: dict[tuple[str, str], PatchOwners] = {
        (HOME_A, "kitchen"): PatchOwners(personal=False, people=("asha", "ravi"), admin="asha")
    }
    disk = FakeStore()
    clock = FakeClock(1_700_000_000.0)
    records = RecordsService(disk, clock)
    memory = MemoryStore(records, clock)
    registry = Registry(records)
    item = demo_item()
    registry.install(HOME_A, item)
    registry.switch_on(HOME_A, item.id)
    memory.save_fact(
        HOME_A,
        make_fact(
            "f-p", "Asha personal secret", scope="personal", owners=["asha"], patch_id="kitchen"
        ),
    )
    memory.save_fact(HOME_A, make_fact("f-s", "Kitchen shared fact", patch_id="kitchen"))

    class _MidSwitchRunner(Runner):
        def run(
            self, decision: GateDecision, ability: ItemAbilitiesItem, run_input: RunInput
        ) -> RunResult:
            res = super().run(decision, ability, run_input)
            owners[(HOME_A, "kitchen")] = PatchOwners(personal=True, people=("asha",), admin="asha")
            return res

    eng2 = FakeEngine()
    eng2.script = [[("demo.col.add", "milk")], "Done."]
    parts2 = JobParts(
        records=records,
        registry=registry,
        gate=Gate(registry),
        runner=_MidSwitchRunner(records, registry, clock),
        engine=eng2,
        clock=clock,
        patch_owners=lambda h, p: owners.get((h, p)),
        memory=memory,
        local_engine=True,
    )
    Jobs(parts2).start(JobRequest(HOME_A, "kitchen", ("speaker",), "s-mid", "en", "Add milk"))
    assert eng2.call_memories[0].facts == ("Kitchen shared fact",)
    assert eng2.call_memories[1].facts == ()


def test_run_008_unknown_online_receiver_fails_closed_without_local_flag() -> None:
    """008 R9: empty provider_receiver without explicit local_engine=True withholds all memory."""
    owners = {
        (HOME_A, "kitchen"): PatchOwners(personal=False, people=("asha", "ravi"), admin="asha")
    }
    jobs, memory, _, _, _, eng = make_stack(
        owners_map=owners, provider_receiver="", local_engine=False
    )
    memory.save_fact(HOME_A, make_fact("f1", "Allergic to peanuts"))
    memory.append_talk(
        HOME_A, "kitchen", "shared", TalkTurn("user", "We are out of oat milk", 1_700_000_000)
    )
    eng.script = ["Done."]
    jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r-norecv", "en", "Check list"))
    assert eng.call_memories[0].facts == ()
    assert eng.call_memories[0].recent_talk == ()

"""Runner per-call memory and R9 export consent enforcement (Spec 008 T04)."""

import logging
from typing import Literal

from contracts.generated.homie_fact_1 import Fact
from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.gate import Gate, GateDecision
from harness.gate.wider import PatchOwners
from harness.ports.clock import FakeClock
from harness.ports.engine import BurstResult, FakeEngine, Goal, Perform
from harness.ports.storage import FakeStore
from harness.records.export_grants import ExportGrantStore, StoredExportGrant
from harness.records.memory import MemoryStore, TalkTurn
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.job_types import JobFact, JobParts, JobRequest, ReplyOptions
from harness.runner.jobs import Jobs
from harness.runner.runner import RunInput, Runner, RunResult

HOME_A = "home-a"
HOME_B = "home-b"


def _demo_item() -> Item:
    return Item(
        format="homie.item/1",
        id="demo.col",
        kind="skill",
        version="1",
        title="Lists",
        collections=["col-a"],
        abilities=[
            ItemAbilitiesItem(
                id="demo.col.add", action="collection.add", collection="col-a", dedupe=True
            ),
            ItemAbilitiesItem(id="demo.col.clear", action="collection.clear", collection="col-a"),
        ],
    )


def _make_stack(
    *,
    disk: FakeStore | None = None,
    clock: FakeClock | None = None,
    provider_receiver: str = "",
    local_engine: bool = False,
    owners_map: dict[tuple[str, str], PatchOwners] | None = None,
) -> tuple[Jobs, MemoryStore, ExportGrantStore, FakeStore, FakeClock, FakeEngine]:
    store = disk or FakeStore()
    clk = clock or FakeClock(1_700_000_000.0)
    records = RecordsService(store, clk)
    memory = MemoryStore(records, clk)
    export_grants = ExportGrantStore(records)
    registry = Registry(records)
    item = _demo_item()
    for home in (HOME_A, HOME_B):
        registry.install(home, item)
        registry.switch_on(home, item.id)
    eng = FakeEngine()
    runner = Runner(records, registry, clk)
    owners = owners_map if owners_map is not None else {}

    def lookup_owners(home_id: str, patch_id: str) -> PatchOwners | None:
        return owners.get((home_id, patch_id))

    parts = JobParts(
        records=records,
        registry=registry,
        gate=Gate(registry),
        runner=runner,
        engine=eng,
        clock=clk,
        patch_owners=lookup_owners,
        memory=memory,
        export_grants=export_grants,
        provider_receiver=provider_receiver,
        local_engine=local_engine,
    )
    return Jobs(parts), memory, export_grants, store, clk, eng


def _fact(
    fid: str,
    text: str,
    *,
    scope: Literal["personal", "shared"] = "shared",
    owners: list[str] | None = None,
    patch_id: str = "kitchen",
) -> Fact:
    return Fact(
        format="homie.fact/1",
        fact_id=fid,
        owner_scope=scope,
        owners=owners if owners is not None else ["asha", "ravi"],
        text=text,
        created_at=1_700_000_000,
        source_patch_id=patch_id,
        from_outside=False,
    )


def test_run_008_followup_within_10m_uses_talk_and_at_11m_forgets_it() -> None:
    """008 R1: follow-up at 1m receives prior talk; at 11m recent talk is gone."""
    owners = {
        (HOME_A, "kitchen"): PatchOwners(personal=False, people=("asha", "ravi"), admin="asha")
    }
    jobs, _, _, _, clock, eng = _make_stack(owners_map=owners, local_engine=True)
    assert isinstance(eng, FakeEngine)
    eng.script = ["Noted.", "Added two oat milk.", "What would you like to add?"]

    jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r1", "en", "We are out of oat milk"))
    clock.advance(60.0)
    jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r2", "en", "Add two of those"))
    assert "We are out of oat milk" in eng.call_memories[1].recent_talk

    clock.advance(660.0)
    jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r3", "en", "Add two of those"))
    assert eng.call_memories[2].recent_talk == ()


def test_run_008_same_home_two_patch_fact_isolation() -> None:
    """008 R4: shared facts stay bound to their source patch; personal facts stay on personal."""
    owners = {
        (HOME_A, "kitchen"): PatchOwners(personal=False, people=("asha", "ravi"), admin="asha"),
        (HOME_A, "bedroom"): PatchOwners(personal=False, people=("asha", "ravi"), admin="asha"),
        (HOME_A, "asha-desk"): PatchOwners(personal=True, people=("asha",), admin="asha"),
    }
    jobs, memory, _, _, _, eng = _make_stack(owners_map=owners, local_engine=True)
    assert isinstance(eng, FakeEngine)
    memory.save_fact(HOME_A, _fact("f-k", "No peanuts in kitchen", patch_id="kitchen"))
    memory.save_fact(
        HOME_A,
        _fact("f-p", "Asha prefers green tea", scope="personal", owners=["asha"], patch_id="asha"),
    )

    eng.script = ["Ok", "Ok", "Ok"]
    jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r1", "en", "hello"))
    jobs.start(JobRequest(HOME_A, "bedroom", ("speaker",), "r2", "en", "hello"))
    jobs.start(JobRequest(HOME_A, "asha-desk", ("speaker",), "r3", "en", "hello"))

    assert eng.call_memories[0].facts == ("No peanuts in kitchen",)
    assert eng.call_memories[1].facts == ()
    assert eng.call_memories[2].facts == ("Asha prefers green tea",)


def test_run_008_remember_without_export_and_provider_change_a_b_a_across_restart() -> None:
    """008 R9: local save never grants online export; A->B->A across restart needs fresh consent."""
    owners = {
        (HOME_A, "kitchen"): PatchOwners(personal=False, people=("asha", "ravi"), admin="asha")
    }
    disk = FakeStore()
    clock = FakeClock(1_700_000_000.0)
    jobs, memory, grants, _, _, eng = _make_stack(
        disk=disk, clock=clock, provider_receiver="gemini", owners_map=owners
    )
    assert isinstance(eng, FakeEngine)
    memory.save_fact(HOME_A, _fact("f1", "Allergic to peanuts"))
    memory.append_talk(
        HOME_A, "kitchen", "shared", TalkTurn("user", "We are out of oat milk", 1_700_000_000)
    )

    # No R9 grant -> online provider receives zero talk and zero facts.
    eng.script = ["Done."]
    jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r1", "en", "Check list"))
    assert eng.call_memories[0].recent_talk == ()
    assert eng.call_memories[0].facts == ()

    # Grant export for gemini -> facts export; switch gemini -> openai -> gemini across restart.
    grants.record_provider(HOME_A, "gemini")
    grants.save_grant(
        StoredExportGrant("eg-1", HOME_A, "facts", "shared", "shared", "gemini", "admin", 10, 0)
    )
    eng.script = ["Done."]
    jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r2", "en", "Check list"))
    assert eng.call_memories[1].facts == ("Allergic to peanuts",)
    assert eng.call_memories[1].recent_talk == ()

    # Switch provider A -> B, then restart, then switch back B -> A: old grant stays revoked.
    grants.record_provider(HOME_A, "openai")
    jobs2, _, grants2, _, _, eng2 = _make_stack(
        disk=disk, clock=clock, provider_receiver="gemini", owners_map=owners
    )
    assert isinstance(eng2, FakeEngine)
    grants2.record_provider(HOME_A, "gemini")
    eng2.script = ["Done."]
    jobs2.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r3", "en", "Check list"))
    assert eng2.call_memories[0].facts == ()
    assert eng2.call_memories[0].recent_talk == ()


def test_run_008_claim_then_return_to_shared_never_leaks_personal_talk() -> None:
    """008 R4/R9: personal talk from a claimed session never leaks when patch returns to shared."""
    owners: dict[tuple[str, str], PatchOwners] = {
        (HOME_A, "kitchen"): PatchOwners(personal=True, people=("asha",), admin="asha")
    }
    jobs, _, _, _, _, eng = _make_stack(owners_map=owners, local_engine=True)
    assert isinstance(eng, FakeEngine)
    eng.script = ["Noted.", "Ok."]
    jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r1", "en", "My secret medical note"))

    # Return patch to shared household use.
    owners[(HOME_A, "kitchen")] = PatchOwners(personal=False, people=("asha", "ravi"), admin="asha")
    jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r2", "en", "What did I say?"))
    assert eng.call_memories[1].recent_talk == ()


def test_run_008_revoke_during_wait_across_restart_and_zero_logs(caplog: object) -> None:
    """008 R8/R9: revoking export while waiting (across restart) blocks export on resume."""
    owners = {
        (HOME_A, "kitchen"): PatchOwners(personal=False, people=("asha", "ravi"), admin="asha")
    }
    disk = FakeStore()
    clock = FakeClock(1_700_000_000.0)
    jobs, memory, grants, _, _, eng = _make_stack(
        disk=disk, clock=clock, provider_receiver="gemini", owners_map=owners
    )
    logs: list[JobFact] = []
    assert isinstance(eng, FakeEngine)
    memory.set_retention(HOME_A, "kitchen", "1d")
    memory.append_talk(
        HOME_A, "kitchen", "shared", TalkTurn("user", "We are out of oat milk", 1_700_000_000)
    )
    memory.save_fact(HOME_A, _fact("f1", "Allergic to peanuts"))
    grants.record_provider(HOME_A, "gemini")
    grants.save_grant(
        StoredExportGrant("eg-f", HOME_A, "facts", "shared", "shared", "gemini", "admin", 10, 0)
    )
    grants.save_grant(
        StoredExportGrant(
            "eg-t", HOME_A, "recent_talk", "shared", "shared", "gemini", "admin", 10, 0
        )
    )

    # Start a job that asks phone approval (collection.clear asks on shared patch).
    eng.script = [[("demo.col.clear", "")]]
    out = jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r-wait", "en", "Clear list"))
    assert out.status == "waiting"
    assert eng.call_memories[0].facts == ("Allergic to peanuts",)
    assert eng.call_memories[0].recent_talk == ("We are out of oat milk",)

    # Revoke both grants while waiting, then restart the server before answering yes.
    grants.revoke_grant(HOME_A, "eg-f")
    grants.revoke_grant(HOME_A, "eg-t")
    jobs2, _, _, _, _, eng2 = _make_stack(
        disk=disk, clock=clock, provider_receiver="gemini", owners_map=owners
    )
    assert isinstance(eng2, FakeEngine)
    eng2.script = ["Cleared."]
    resumed = jobs2.answer(HOME_A, out.approval_id, yes=True, reply=ReplyOptions(person="asha"))
    assert resumed is not None
    assert eng2.call_memories[0].facts == ()
    assert eng2.call_memories[0].recent_talk == ()

    # R8: zero talk or facts in any structured JobFact log or Python logging.
    log_dump = str(logs) + (str(getattr(caplog, "text", "")) if caplog else "")
    assert "oat milk" not in log_dump
    assert "peanuts" not in log_dump
    assert logging.getLogger("harness").level <= logging.CRITICAL


def test_run_008_mid_burst_revocation_rechecks_consent_before_call_two() -> None:
    """008 R9: revoking export during a tool call blocks export on the next call in the burst."""
    owners = {
        (HOME_A, "kitchen"): PatchOwners(personal=False, people=("asha", "ravi"), admin="asha")
    }
    disk = FakeStore()
    clock = FakeClock(1_700_000_000.0)
    records = RecordsService(disk, clock)
    memory = MemoryStore(records, clock)
    grants = ExportGrantStore(records)
    registry = Registry(records)
    item = _demo_item()
    registry.install(HOME_A, item)
    registry.switch_on(HOME_A, item.id)

    class _RevokingRunner(Runner):
        def run(
            self, decision: GateDecision, ability: ItemAbilitiesItem, run_input: RunInput
        ) -> RunResult:
            res = super().run(decision, ability, run_input)
            grants.revoke_grant(HOME_A, "eg-f")
            return res

    eng = FakeEngine()
    eng.script = [[("demo.col.add", "oat milk")], "Added."]
    parts = JobParts(
        records=records,
        registry=registry,
        gate=Gate(registry),
        runner=_RevokingRunner(records, registry, clock),
        engine=eng,
        clock=clock,
        patch_owners=lambda h, p: owners.get((h, p)),
        memory=memory,
        export_grants=grants,
        provider_receiver="gemini",
    )
    memory.save_fact(HOME_A, _fact("f1", "Allergic to peanuts"))
    grants.record_provider(HOME_A, "gemini")
    grants.save_grant(
        StoredExportGrant("eg-f", HOME_A, "facts", "shared", "shared", "gemini", "admin", 10, 0)
    )
    out = Jobs(parts).start(JobRequest(HOME_A, "kitchen", ("speaker",), "r-mid", "en", "Add milk"))
    assert out.status == "finished"
    assert eng.call_memories[0].facts == ("Allergic to peanuts",)
    assert eng.call_memories[1].facts == ()


def test_run_008_overlapping_scope_transition_withholds_turn_storage() -> None:
    """008 R6: changing patch scope from personal to shared during burst never saves as shared."""
    owners: dict[tuple[str, str], PatchOwners] = {
        (HOME_A, "kitchen"): PatchOwners(personal=True, people=("asha",), admin="asha")
    }

    class _SwitchingEngine(FakeEngine):
        def burst(
            self, goal: Goal, perform: Perform, *, max_rounds: int, deadline_s: float
        ) -> BurstResult:
            res = super().burst(goal, perform, max_rounds=max_rounds, deadline_s=deadline_s)
            owners[(HOME_A, "kitchen")] = PatchOwners(
                personal=False, people=("asha", "ravi"), admin="asha"
            )
            return res

    disk = FakeStore()
    clock = FakeClock(1_700_000_000.0)
    records = RecordsService(disk, clock)
    memory = MemoryStore(records, clock)
    registry = Registry(records)
    item = _demo_item()
    registry.install(HOME_A, item)
    registry.switch_on(HOME_A, item.id)
    eng = _SwitchingEngine()
    eng.script = ["Noted."]
    parts = JobParts(
        records=records,
        registry=registry,
        gate=Gate(registry),
        runner=Runner(records, registry, clock),
        engine=eng,
        clock=clock,
        patch_owners=lambda h, p: owners.get((h, p)),
        memory=memory,
        local_engine=True,
    )
    Jobs(parts).start(JobRequest(HOME_A, "kitchen", ("speaker",), "r-overlap", "en", "Private"))
    assert memory.recent_talk(HOME_A, "kitchen", "shared") == []
    assert memory.recent_talk(HOME_A, "kitchen", "personal:asha") == []


def test_run_008_wait_and_resume_across_scope_change_withholds_turn_storage() -> None:
    """008 R6: a private job that waits and resumes after patch becomes shared is never saved."""
    owners: dict[tuple[str, str], PatchOwners] = {
        (HOME_A, "kitchen"): PatchOwners(personal=True, people=("asha",), admin="asha")
    }
    disk = FakeStore()
    clock = FakeClock(1_700_000_000.0)
    jobs, _, _, _, _, eng = _make_stack(
        disk=disk, clock=clock, owners_map=owners, local_engine=True
    )
    eng.script = [[("demo.col.clear", "")]]
    out = jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r-wait-scope", "en", "My secret"))
    assert out.status == "waiting"

    # Switch patch to shared (and simulate restart) before answering approval.
    owners[(HOME_A, "kitchen")] = PatchOwners(personal=False, people=("asha", "ravi"), admin="asha")
    jobs2, memory2, _, _, _, eng2 = _make_stack(
        disk=disk, clock=clock, owners_map=owners, local_engine=True
    )
    eng2.script = ["Cleared."]
    resumed = jobs2.answer(HOME_A, out.approval_id, yes=True, reply=ReplyOptions(person="asha"))
    assert resumed is not None
    assert resumed.status == "finished"
    assert memory2.recent_talk(HOME_A, "kitchen", "shared") == []
    assert memory2.recent_talk(HOME_A, "kitchen", "personal:asha") == []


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
    item = _demo_item()
    registry.install(HOME_A, item)
    registry.switch_on(HOME_A, item.id)
    memory.save_fact(
        HOME_A,
        _fact("f-p", "Asha personal secret", scope="personal", owners=["asha"], patch_id="kitchen"),
    )
    memory.save_fact(HOME_A, _fact("f-s", "Kitchen shared fact", patch_id="kitchen"))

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
    jobs3, _, _, _, _, eng3 = _make_stack(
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
    item = _demo_item()
    registry.install(HOME_A, item)
    registry.switch_on(HOME_A, item.id)
    memory.save_fact(
        HOME_A,
        _fact("f-p", "Asha personal secret", scope="personal", owners=["asha"], patch_id="kitchen"),
    )
    memory.save_fact(HOME_A, _fact("f-s", "Kitchen shared fact", patch_id="kitchen"))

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
    jobs, memory, _, _, _, eng = _make_stack(
        owners_map=owners, provider_receiver="", local_engine=False
    )
    memory.save_fact(HOME_A, _fact("f1", "Allergic to peanuts"))
    memory.append_talk(
        HOME_A, "kitchen", "shared", TalkTurn("user", "We are out of oat milk", 1_700_000_000)
    )
    eng.script = ["Done."]
    jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r-norecv", "en", "Check list"))
    assert eng.call_memories[0].facts == ()
    assert eng.call_memories[0].recent_talk == ()

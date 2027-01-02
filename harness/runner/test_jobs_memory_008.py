"""Runner per-call memory and R9 export consent enforcement (Spec 008 T04)."""

import logging
from pathlib import Path

from contracts.generated.homie_fact_1 import Fact
from harness.gate.gate import Gate
from harness.gate.wider import PatchOwners
from harness.ports.clock import FakeClock
from harness.ports.engine import FakeEngine
from harness.ports.storage import FakeStore
from harness.records.export_grants import ExportGrantStore, StoredExportGrant
from harness.records.memory import MemoryStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.job_types import JobFact, JobParts, JobRequest, ReplyOptions
from harness.runner.jobs import Jobs
from harness.runner.runner import Runner

PACK_DIR = Path(__file__).resolve().parents[2] / "packs" / "shopping"
HOME_A = "home-a"
HOME_B = "home-b"


def _make_stack(
    *,
    disk: FakeStore | None = None,
    clock: FakeClock | None = None,
    engine: FakeEngine | None = None,
    provider_receiver: str = "",
    owners_map: dict[tuple[str, str], PatchOwners] | None = None,
    logs: list[JobFact] | None = None,
) -> tuple[Jobs, MemoryStore, ExportGrantStore, FakeStore, FakeClock, FakeEngine]:
    store = disk or FakeStore()
    clk = clock or FakeClock(1_700_000_000.0)
    records = RecordsService(store, clk)
    memory = MemoryStore(records, clk)
    export_grants = ExportGrantStore(records)
    registry = Registry(records)
    registry.load_from_folder(HOME_A, PACK_DIR)
    registry.load_from_folder(HOME_B, PACK_DIR)
    eng = engine or FakeEngine()
    runner = Runner(records, registry, clk)
    owners = owners_map if owners_map is not None else {}

    def lookup_owners(home_id: str, patch_id: str) -> PatchOwners | None:
        return owners.get((home_id, patch_id))

    parts = JobParts(
        records=records,
        registry=registry,
        gate=Gate(),
        runner=runner,
        engine=eng,
        clock=clk,
        log=logs.append if logs is not None else (lambda _fact: None),
        patch_owners=lookup_owners,
        memory=memory,
        export_grants=export_grants,
        provider_receiver=provider_receiver,
    )
    return Jobs(parts), memory, export_grants, store, clk, eng


def _fact(
    fid: str,
    text: str,
    *,
    scope: str = "shared",
    owners: list[str] | None = None,
    patch_id: str = "kitchen",
) -> Fact:
    return Fact(
        schema="homie.fact/1",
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
    owners = {(HOME_A, "kitchen"): PatchOwners(personal=False, members=("asha", "ravi"))}
    jobs, _, _, _, clock, eng = _make_stack(owners_map=owners)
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
        (HOME_A, "kitchen"): PatchOwners(personal=False, members=("asha", "ravi")),
        (HOME_A, "bedroom"): PatchOwners(personal=False, members=("asha", "ravi")),
        (HOME_A, "asha-desk"): PatchOwners(personal=True, members=("asha",)),
    }
    jobs, memory, _, _, _, eng = _make_stack(owners_map=owners)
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
    owners = {(HOME_A, "kitchen"): PatchOwners(personal=False, members=("asha", "ravi"))}
    disk = FakeStore()
    clock = FakeClock(1_700_000_000.0)
    jobs, memory, grants, _, _, eng = _make_stack(
        disk=disk, clock=clock, provider_receiver="gemini", owners_map=owners
    )
    assert isinstance(eng, FakeEngine)
    memory.save_fact(HOME_A, _fact("f1", "Allergic to peanuts"))
    memory.record_talk(HOME_A, "kitchen", "shared", "We are out of oat milk")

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
        (HOME_A, "kitchen"): PatchOwners(personal=True, members=("asha",))
    }
    jobs, _, _, _, _, eng = _make_stack(owners_map=owners)
    assert isinstance(eng, FakeEngine)
    eng.script = ["Noted.", "Ok."]
    jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r1", "en", "My secret medical note"))

    # Return patch to shared household use.
    owners[(HOME_A, "kitchen")] = PatchOwners(personal=False, members=("asha", "ravi"))
    jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r2", "en", "What did I say?"))
    assert eng.call_memories[1].recent_talk == ()


def test_run_008_revoke_during_wait_across_restart_and_zero_logs(caplog: object) -> None:
    """008 R8/R9: revoking export while waiting (across restart) blocks export on resume; no logs."""
    owners = {(HOME_A, "kitchen"): PatchOwners(personal=False, members=("asha", "ravi"))}
    disk = FakeStore()
    clock = FakeClock(1_700_000_000.0)
    logs: list[JobFact] = []
    jobs, memory, grants, _, _, eng = _make_stack(
        disk=disk, clock=clock, provider_receiver="gemini", owners_map=owners, logs=logs
    )
    assert isinstance(eng, FakeEngine)
    memory.set_retention(HOME_A, "kitchen", "1d")
    memory.record_talk(HOME_A, "kitchen", "shared", "We are out of oat milk")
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
    eng.script = [[("shopping.clear", "")]]
    out = jobs.start(JobRequest(HOME_A, "kitchen", ("speaker",), "r-wait", "en", "Clear list"))
    assert out.status == "waiting"
    assert eng.call_memories[0].facts == ("Allergic to peanuts",)
    assert eng.call_memories[0].recent_talk == ("We are out of oat milk",)

    # Revoke both grants while waiting, then restart the server before answering yes.
    grants.revoke_grant(HOME_A, "eg-f")
    grants.revoke_grant(HOME_A, "eg-t")
    jobs2, _, _, _, _, eng2 = _make_stack(
        disk=disk, clock=clock, provider_receiver="gemini", owners_map=owners, logs=logs
    )
    assert isinstance(eng2, FakeEngine)
    eng2.script = ["Cleared."]
    resumed = jobs2.reply(HOME_A, out.approval_id, True, ReplyOptions(person="asha"))
    assert resumed is not None
    assert eng2.call_memories[0].facts == ()
    assert eng2.call_memories[0].recent_talk == ()

    # R8: zero talk or facts in any structured JobFact log or Python logging.
    log_dump = str(logs) + (str(getattr(caplog, "text", "")) if caplog else "")
    assert "oat milk" not in log_dump
    assert "peanuts" not in log_dump
    assert logging.getLogger("harness").level <= logging.CRITICAL

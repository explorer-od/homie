"""ADK engine per-call R9 memory enforcement and mid-burst revocation (Spec 008 T04)."""

import logging
from collections.abc import AsyncGenerator
from pathlib import Path
from typing import override

from google.adk.models import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field

from contracts.generated.homie_fact_1 import Fact
from contracts.generated.homie_item_1 import ItemAbilitiesItem
from harness.adapters.adk.engine import AdkEngine
from harness.gate.gate import Gate, GateDecision
from harness.gate.wider import PatchOwners
from harness.ports.clock import FakeClock
from harness.ports.engine import Goal, MemoryContext, Offer, Outcome
from harness.ports.storage import FakeStore
from harness.records.export_grants import ExportGrantStore, StoredExportGrant
from harness.records.memory import MemoryStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.job_types import JobParts, JobRequest
from harness.runner.jobs import Jobs
from harness.runner.runner import RunInput, Runner, RunResult

USAGE = types.GenerateContentResponseUsageMetadata(
    prompt_token_count=7, candidates_token_count=2, thoughts_token_count=1
)
OFFERS = (Offer("demo.lists.add", "Add one thing."),)


class _RecordingLlm(BaseLlm):
    """Records full system_instruction and contents on every outbound call."""

    model: str = "recording"
    turns: int = 0
    seen_instructions: list[str] = Field(default_factory=list[str])
    seen_contents: list[str] = Field(default_factory=list[str])

    @override
    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse]:
        del stream
        self.turns += 1
        self.seen_instructions.append(
            llm_request.config.model_dump_json(include={"system_instruction"})
        )
        self.seen_contents.append(str(llm_request.contents))
        if self.turns == 1:
            name = next(iter(llm_request.tools_dict))
            parts = [
                types.Part(text="Remembering peanut allergy", thought=True),
                types.Part(function_call=types.FunctionCall(name=name, args={"value": "oat milk"})),
            ]
        else:
            parts = [types.Part(text="Added oat milk.")]
        yield LlmResponse(content=types.Content(role="model", parts=parts), usage_metadata=USAGE)


def test_adk_008_revoking_consent_mid_burst_starts_clean_session_without_revoked_text() -> None:
    """008 R9: revoking export consent between call 1 and call 2 removes revoked text on call 2."""
    allowed = {"ok": True}
    secret_talk = "We are out of oat milk"
    secret_fact = "Allergic to peanuts"

    def supplier() -> MemoryContext:
        if allowed["ok"]:
            return MemoryContext(recent_talk=(secret_talk,), facts=(secret_fact,))
        return MemoryContext()

    def perform(_ability_id: str, _value: str) -> Outcome:
        # Simulate R9 export grant being revoked while the tool executes.
        allowed["ok"] = False
        return Outcome("done", "added")

    model = _RecordingLlm()
    goal = Goal("Add two of those", "en", OFFERS, memory_for_call=supplier)
    result = AdkEngine(lambda: model).burst(goal, perform, max_rounds=6, deadline_s=5.0)

    assert result.status == "finished"
    assert result.text == "Added oat milk."
    assert model.turns == 2
    # Call 1 had consent and received both recent talk and lasting fact.
    assert secret_talk in model.seen_instructions[0]
    assert secret_fact in model.seen_instructions[0]
    # Call 2 ran in a fresh session after revocation: zero revoked text in prompt OR history.
    assert secret_talk not in model.seen_instructions[1]
    assert secret_fact not in model.seen_instructions[1]
    assert secret_talk not in model.seen_contents[1]
    assert secret_fact not in model.seen_contents[1]
    assert "peanut" not in model.seen_contents[1].lower()
    # Factual completed step from call 1 is preserved in the fresh session.
    assert "demo.lists.add(oat milk): done added" in model.seen_contents[1]


def test_adk_008_mid_burst_revocation_respects_max_rounds_limit() -> None:
    """008 R9: restarting a session after mid-burst revocation never exceeds max_rounds."""
    allowed = {"ok": True}

    def supplier() -> MemoryContext:
        return MemoryContext(facts=("Allergic to peanuts",)) if allowed["ok"] else MemoryContext()

    def perform(_ability_id: str, _value: str) -> Outcome:
        allowed["ok"] = False
        return Outcome("done", "added")

    model = _RecordingLlm()
    goal = Goal("Add two of those", "en", OFFERS, memory_for_call=supplier)
    result = AdkEngine(lambda: model).burst(goal, perform, max_rounds=1, deadline_s=5.0)

    assert result.status == "limit"
    assert model.turns == 1


def test_adk_008_jobs_mid_burst_revocation_with_recording_provider() -> None:
    """008 R9: Jobs + AdkEngine enforces revocation between call 1 and call 2 inside one burst."""
    home_id = "home-a"
    pack_dir = Path(__file__).resolve().parents[2] / "packs" / "shopping"
    owners = {(home_id, "kitchen"): PatchOwners(personal=False, members=("asha", "ravi"))}
    model = _RecordingLlm()
    disk = FakeStore()
    clock = FakeClock(1_700_000_000.0)
    records = RecordsService(disk, clock)
    memory = MemoryStore(records, clock)
    grants = ExportGrantStore(records)
    registry = Registry(records)
    registry.load_from_folder(home_id, pack_dir)

    class _RevokingRunner(Runner):
        def run(
            self, decision: GateDecision, ability: ItemAbilitiesItem, run_input: RunInput
        ) -> RunResult:
            res = super().run(decision, ability, run_input)
            grants.revoke_grant(home_id, "eg-f")
            return res

    parts = JobParts(
        records=records,
        registry=registry,
        gate=Gate(),
        runner=_RevokingRunner(records, registry, clock),
        engine=AdkEngine(lambda: model),
        clock=clock,
        patch_owners=lambda h, p: owners.get((h, p)),
        memory=memory,
        export_grants=grants,
        provider_receiver="gemini",
    )
    jobs = Jobs(parts)
    memory.save_fact(
        home_id,
        Fact(
            schema="homie.fact/1",
            fact_id="f1",
            owner_scope="shared",
            owners=["asha", "ravi"],
            text="Allergic to peanuts",
            created_at=1_700_000_000,
            source_patch_id="kitchen",
            from_outside=False,
        ),
    )
    grants.record_provider(home_id, "gemini")
    grants.save_grant(
        StoredExportGrant("eg-f", home_id, "facts", "shared", "shared", "gemini", "admin", 10, 0)
    )

    out = jobs.start(JobRequest(home_id, "kitchen", ("speaker",), "r-mid", "en", "Add oat milk"))
    assert out.status == "finished"
    assert model.turns == 2
    assert "Allergic to peanuts" in model.seen_instructions[0]
    assert "Allergic to peanuts" not in model.seen_instructions[1]
    assert "Allergic to peanuts" not in model.seen_contents[1]
    assert logging.getLogger("google_adk").level > logging.CRITICAL

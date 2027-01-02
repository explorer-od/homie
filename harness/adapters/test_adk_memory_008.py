"""ADK engine per-call R9 memory enforcement and mid-burst revocation (Spec 008 T04)."""

from collections.abc import AsyncGenerator
from typing import override

from google.adk.models import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field

from harness.adapters.adk.engine import AdkEngine
from harness.ports.engine import Goal, MemoryContext, Offer, Outcome

USAGE = types.GenerateContentResponseUsageMetadata(
    prompt_token_count=7, candidates_token_count=2, thoughts_token_count=1
)
OFFERS = (Offer("demo.lists.add", "Add one thing."),)
TWO_TURNS = 2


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
    recent_line = "We are out of oat milk"
    fact_line = "Allergic to peanuts"

    def supplier() -> MemoryContext:
        if allowed["ok"]:
            return MemoryContext(recent_talk=(recent_line,), facts=(fact_line,))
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
    assert model.turns == TWO_TURNS
    # Call 1 had consent and received both recent talk and lasting fact.
    assert recent_line in model.seen_instructions[0]
    assert fact_line in model.seen_instructions[0]
    # Call 2 ran in a fresh session after revocation: zero revoked text in prompt OR history.
    assert recent_line not in model.seen_instructions[1]
    assert fact_line not in model.seen_instructions[1]
    assert recent_line not in model.seen_contents[1]
    assert fact_line not in model.seen_contents[1]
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

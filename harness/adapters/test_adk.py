"""The ADK adapter passes the shared engine tests with a written-in model (ADP-1, ADP-2)."""

import asyncio
from collections.abc import AsyncGenerator
from typing import override

import pytest
from google.adk.models import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field

from harness.adapters.adk.engine import AdkEngine
from harness.ports.engine import Goal, Offer, Outcome, PastStep
from harness.ports.errors import EngineError, PortTimeoutError
from harness.ports.test_shared import run_engine_contract_tests

SAID = "private words"
OFFERS = (
    Offer("demo.lists.add", "Add one thing."),
    Offer("demo_lists_add", "A second ability whose name looks the same."),
)
USAGE = types.GenerateContentResponseUsageMetadata(
    prompt_token_count=7, candidates_token_count=2, thoughts_token_count=1
)


class WrittenModel(BaseLlm):
    """Asks for the first tool, then speaks. In ``forever`` it never stops asking."""

    model: str = "written"
    mode: str = "once"
    turns: int = 0
    calls: int = 1
    seen: list[str] = Field(default_factory=list[str])
    instructions: list[str] = Field(default_factory=list[str])
    thinking_levels: list[types.ThinkingLevel | None] = Field(
        default_factory=list[types.ThinkingLevel | None]
    )

    @override
    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse]:
        """Answer the way the mode says."""
        del stream
        self.turns += 1
        tc = llm_request.config.thinking_config
        self.thinking_levels.append(tc.thinking_level if tc is not None else None)
        self.instructions.append(llm_request.config.model_dump_json(include={"system_instruction"}))
        self.seen.append(str(llm_request.contents[0].parts))
        if self.mode == "breaks":
            raise RuntimeError(SAID)
        if self.mode == "gives-up":
            raise TimeoutError(SAID)
        if self.mode == "slow":
            await asyncio.sleep(2)
        if self.mode != "forever" and self.turns > 1:
            parts = [types.Part(text="thinking", thought=True), types.Part(text="Added.")]
        else:
            names = list(llm_request.tools_dict)
            parts = [
                types.Part(function_call=types.FunctionCall(name=name, args={"value": "shampoo"}))
                for name in names[: self.calls]
            ]
        yield LlmResponse(content=types.Content(role="model", parts=parts), usage_metadata=USAGE)


def _done(_ability_id: str, _value: str) -> Outcome:
    return Outcome("done")


def _make(mode: str, calls: int = 1) -> tuple[AdkEngine, Goal]:
    model = WrittenModel(mode=mode, calls=calls, seen=[])
    return AdkEngine(lambda: model), Goal("we are out of shampoo", "en", OFFERS)


def test_adp1_the_adk_adapter_passes_the_shared_engine_tests() -> None:
    run_engine_contract_tests(_make)


def test_adp1_words_cost_and_past_steps_are_passed_through() -> None:
    model = WrittenModel(seen=[])
    past = (PastStep("demo.lists.add", "soap", Outcome("done", "saved")),)
    goal = Goal("we are out of soap", "mr-IN", OFFERS, past)
    result = AdkEngine(lambda: model).burst(goal, _done, max_rounds=6, deadline_s=5.0)
    assert (result.status, result.text, result.rounds) == ("finished", "Added.", 2)
    assert (result.input_tokens, result.output_tokens) == (14, 6)
    assert "demo.lists.add(soap): done saved" in model.seen[0]


def test_adp1_two_calls_in_one_turn_run_in_order_and_stop_at_a_wait() -> None:
    asked: list[str] = []

    def wait(ability_id: str, _value: str) -> Outcome:
        asked.append(ability_id)
        return Outcome("waiting")

    engine, goal = _make("once", calls=2)
    assert engine.burst(goal, wait, max_rounds=6, deadline_s=5.0).status == "waiting"
    assert asked == ["demo.lists.add"]
    asked.clear()

    def done(ability_id: str, _value: str) -> Outcome:
        asked.append(ability_id)
        return Outcome("done")

    engine, goal = _make("once", calls=2)
    engine.burst(goal, done, max_rounds=6, deadline_s=5.0)
    assert asked == ["demo.lists.add", "demo_lists_add"]


def test_adp2_a_broken_or_slow_model_gives_a_port_error_without_words() -> None:
    engine, goal = _make("breaks")
    with pytest.raises(EngineError) as error:
        engine.burst(goal, _done, max_rounds=6, deadline_s=5.0)
    assert SAID not in str(error.value)
    assert error.value.__context__ is None
    engine, goal = _make("gives-up")
    with pytest.raises(EngineError):
        engine.burst(goal, _done, max_rounds=6, deadline_s=5.0)
    engine, goal = _make("slow")
    with pytest.raises(PortTimeoutError):
        engine.burst(goal, _done, max_rounds=6, deadline_s=0.3)


def test_adp1_a_step_still_running_at_the_deadline_is_finished_first() -> None:
    finished: list[str] = []

    def slow(_ability_id: str, value: str) -> Outcome:
        asyncio.run(asyncio.sleep(0.6))
        finished.append(value)
        return Outcome("done")

    engine, goal = _make("once")
    with pytest.raises(PortTimeoutError):
        engine.burst(goal, slow, max_rounds=6, deadline_s=0.3)
    assert finished == ["shampoo"]


def test_adp1_a_google_model_is_built_without_calling_anyone() -> None:
    assert AdkEngine.google("a-model", "a-project").ERRORS


def test_adp1_adk_uses_low_thinking_by_default_and_honors_override() -> None:
    """Decision 0015: ADK defaults to low thinking for fast voice turns and validates overrides."""
    model_low = WrittenModel(seen=[])
    goal = Goal("we are out of shampoo", "en", OFFERS)
    AdkEngine(lambda: model_low).burst(goal, _done, max_rounds=6, deadline_s=5.0)
    assert model_low.thinking_levels
    assert all(level == types.ThinkingLevel.LOW for level in model_low.thinking_levels)

    model_med = WrittenModel(seen=[])
    AdkEngine(lambda: model_med, thinking_level="medium").burst(
        goal, _done, max_rounds=6, deadline_s=5.0
    )
    assert model_med.thinking_levels
    assert all(level == types.ThinkingLevel.MEDIUM for level in model_med.thinking_levels)

    with pytest.raises(ValueError, match="thinking_level"):
        AdkEngine(lambda: model_low, thinking_level="extreme")

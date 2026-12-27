"""Unknown-usage accounting tests for AdkEngine (ADP-1, R12, R15)."""

import asyncio
from collections.abc import AsyncGenerator
from typing import override

import pytest
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse

from harness.adapters.adk.engine import AdkEngine
from harness.adapters.test_adk import WrittenModel
from harness.ports.engine import Goal, Offer, Outcome
from harness.ports.errors import PortTimeoutError

SPENT = (7, 3)


class _DropUsageModel(WrittenModel):
    """Drops usage_metadata on selected 1-based turns."""

    drop_turns: tuple[int, ...] = ()

    @override
    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse]:
        turn_no = self.turns + 1
        async for reply in super().generate_content_async(llm_request, stream):
            if turn_no in self.drop_turns:
                reply.usage_metadata = None
            yield reply


class _PartialThenTimeoutModel(WrittenModel):
    """Reports usage on turn 1 and times out on turn 2."""

    @override
    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse]:
        if self.turns >= 1:
            await asyncio.sleep(2)
        async for reply in super().generate_content_async(llm_request, stream):
            yield reply


def test_adp1_no_usage_after_tool_stops_before_next_model_call() -> None:
    """Missing usage on turn 1 stops before a second paid model turn."""
    model = _DropUsageModel(drop_turns=(1,))
    goal = Goal("soap", "en", (Offer("demo.col.add", "Add."),))
    result = AdkEngine(lambda: model).burst(
        goal, lambda _a, _v: Outcome("done"), max_rounds=6, deadline_s=5.0
    )
    assert result.status == "limit"
    assert result.usage_unknown is True
    assert result.rounds == 1
    assert model.turns == 1


def test_adp1_missing_final_usage_preserves_earlier_tokens() -> None:
    """Missing usage on the final turn keeps turn-1 tokens and marks usage_unknown."""
    model = _DropUsageModel(drop_turns=(2,))
    goal = Goal("soap", "en", (Offer("demo.col.add", "Add."),))
    result = AdkEngine(lambda: model).burst(
        goal, lambda _a, _v: Outcome("done"), max_rounds=6, deadline_s=5.0
    )
    assert result.status == "limit"
    assert result.usage_unknown is True
    assert (result.input_tokens, result.output_tokens) == SPENT


def test_adp1_partial_usage_then_timeout_preserves_tokens_and_marks_unknown() -> None:
    """A timeout after turn 1 preserves measured tokens and sets usage_unknown."""
    model = _PartialThenTimeoutModel()
    goal = Goal("soap", "en", (Offer("demo.col.add", "Add."),))
    with pytest.raises(PortTimeoutError) as caught:
        AdkEngine(lambda: model).burst(
            goal, lambda _a, _v: Outcome("done"), max_rounds=6, deadline_s=0.5
        )
    assert (caught.value.input_tokens, caught.value.output_tokens) == SPENT
    assert caught.value.usage_unknown is True


class _StreamFinalUsageModel(WrittenModel):
    """Emits a partial chunk without usage followed by a final chunk carrying usage."""

    @override
    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse]:
        async for reply in super().generate_content_async(llm_request, stream):
            partial = reply.model_copy(update={"partial": True, "usage_metadata": None})
            yield partial
            yield reply


def test_adp1_usage_reported_only_on_final_event() -> None:
    """Partial chunks without usage_metadata do not falsely mark a turn unknown."""
    model = _StreamFinalUsageModel(calls=0)
    goal = Goal("soap", "en", ())
    result = AdkEngine(lambda: model).burst(
        goal, lambda _a, _v: Outcome("done"), max_rounds=6, deadline_s=5.0
    )
    assert result.status == "finished"
    assert result.usage_unknown is False
    assert (result.input_tokens, result.output_tokens) == SPENT

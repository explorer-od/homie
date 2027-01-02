"""Personal preferences and clarification references cannot choose an identity (015 R2, R4)."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_request_1 import Request

SCHEMAS = Path(__file__).resolve().parents[1] / "contracts/schemas"


@pytest.mark.still_works("CON-1")
def test_con1_old_requests_and_answers_need_no_conversation_or_question() -> None:
    request = Request.model_validate(
        {"format": "homie.request/1", "request_id": "one", "text": "Tea", "held": True}
    )
    answer = Answer(format="homie.answer/1", request_id="one", status="ask")
    for model in (request, answer):
        assert model.model_dump().get("conversation_id") == ""
        assert model.model_dump().get("question_id") == ""


@pytest.mark.proves("CON-2", kind="very much")
def test_con2_an_oversize_reply_reference_is_refused_in_both_directions() -> None:
    for field in ("question_id", "conversation_id"):
        with pytest.raises(ValidationError, match=field):
            Request.model_validate(
                {
                    "format": "homie.request/1",
                    "request_id": "one",
                    "text": "Tea",
                    "held": True,
                    field: "a" * 65,
                }
            )
        with pytest.raises(ValidationError, match=field):
            Answer.model_validate(
                {"format": "homie.answer/1", "request_id": "one", "status": "ask", field: "a" * 65}
            )


@pytest.mark.proves("SCH-2", kind="another's data")
def test_sch2_preferences_carry_no_authority_or_credentials() -> None:
    path = SCHEMAS / "homie.preferences.1.schema.json"
    assert path.exists()
    assert set(json.loads(path.read_text())["properties"]) == {
        "format",
        "revision",
        "language",
        "bindings",
        "outputs",
        "session_seconds",
        "emergency_number",
    }

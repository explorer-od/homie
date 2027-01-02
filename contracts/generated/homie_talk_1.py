"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Talk(BaseModel):
    "One recording from a patch. Its sound follows as binary messages."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.talk/1"] = Field(description="Message format identifier.")
    request_id: str = Field(
        description="Identifier the patch chose for this recording.", max_length=64, min_length=1
    )
    step: Literal["start", "end", "drop"] = Field(
        description="Whether the recording starts, ends or is thrown away."
    )
    held: Literal[True] = Field(description="Confirms the talk control was held while recording.")
    conversation_id: str = Field(
        default="",
        description="Opaque conversation reference. It grants no access.",
        max_length=64,
        pattern="^[A-Za-z0-9_-]*$",
    )
    question_id: str = Field(
        default="",
        description="Question being answered. Empty for ordinary turns.",
        max_length=64,
        pattern="^[A-Za-z0-9_-]*$",
    )

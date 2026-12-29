"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Request(BaseModel):
    "Words sent by a paired patch while its talk control is held."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.request/1"] = Field(description="Message format identifier.")
    request_id: str = Field(
        description="Unique identifier for this request.", max_length=64, min_length=1
    )
    text: str = Field(
        description="Words captured while the talk control was held.", max_length=500, min_length=1
    )
    held: Literal[True] = Field(description="Confirms the talk control was held when capturing.")
    language: str = Field(
        default="en",
        description="Language tag hint; server checks supported languages.",
        max_length=8,
        min_length=2,
        pattern="^[a-z]{2,3}(-[A-Za-z0-9]{2,4})?$",
    )
    conversation_id: str = Field(
        default="",
        description="Opaque conversation reference. It grants no access.",
        max_length=64,
        pattern="^[A-Za-z0-9_-]*$",
    )
    question_id: str = Field(
        default="",
        description="Question being asked or answered. Empty for ordinary turns.",
        max_length=64,
        pattern="^[A-Za-z0-9_-]*$",
    )

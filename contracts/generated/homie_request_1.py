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
    language: Literal["en", "mr", "hi"] = Field(
        default="en", description="Language hint for matching known phrases."
    )

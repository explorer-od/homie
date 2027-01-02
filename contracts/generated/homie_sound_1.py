"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Sound(BaseModel):
    "One spoken reply. Its sound follows as binary messages."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.sound/1"] = Field(description="Message format identifier.")
    request_id: str = Field(
        description="Request that this reply answers.", max_length=64, min_length=1
    )
    step: Literal["start", "end", "stop"] = Field(
        description="Whether the sound starts, ends or must stop at once."
    )

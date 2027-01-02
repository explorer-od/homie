"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Picture(BaseModel):
    "One picture for a screen. Its dots follow as binary messages."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.picture/1"] = Field(description="Message format identifier.")
    width: int = Field(description="Dots across.", le=1024, ge=1)
    height: int = Field(description="Dots down.", le=1024, ge=1)
    kind: Literal["rgb565"] = Field(description="Two bytes for each dot, the high byte first.")
    byte_count: int = Field(
        description="Bytes that follow: width times height times two.", le=2097152, ge=2
    )
    request_id: str = Field(
        default="", description="Request that it answers. Empty when nobody asked.", max_length=64
    )

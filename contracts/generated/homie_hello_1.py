"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Hello(BaseModel):
    "Status message sent when a paired patch connects or changes."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.hello/1"] = Field(description="Message format identifier.")
    patch_id: str = Field(
        description="Identifier assigned to the patch during pairing.", max_length=64, min_length=1
    )
    working_parts: list[Literal["mic", "speaker", "screen", "light", "button", "buzzer"]] = Field(
        description="Parts currently working on the patch.", max_length=16, min_length=0
    )
    language: Literal["en", "mr", "hi"] = Field(
        default="en", description="Preferred reply language code for this patch."
    )

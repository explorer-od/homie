"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Pair(BaseModel):
    "One-time pairing message sent by a new patch."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.pair/1"] = Field(description="Message format identifier.")
    code: str = Field(
        description="Single-use pairing code issued for a home.",
        max_length=32,
        min_length=6,
        pattern="^[A-Za-z0-9-]+$",
    )
    label: str = Field(description="Short name chosen for the patch.", max_length=64, min_length=1)
    parts: list[
        Annotated[str, Field(max_length=32, min_length=1, pattern="^[a-z][a-z0-9_-]*$")]
    ] = Field(
        description="Working input and output parts on the patch.", max_length=16, min_length=1
    )

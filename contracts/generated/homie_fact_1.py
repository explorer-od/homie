"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Fact(BaseModel):
    "One lasting household or personal fact saved after an explicit yes."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.fact/1"] = Field(description="Message format identifier.")
    fact_id: str = Field(
        description="Unique identifier for this saved fact.", max_length=64, min_length=1
    )
    owner_scope: Literal["personal", "shared"] = Field(
        description="Whether this fact belongs to one person or to shared patch owners."
    )
    owners: list[Annotated[str, Field(max_length=64, min_length=1)]] = Field(
        description="Verified owners (exactly one for personal facts).", max_length=32, min_length=1
    )
    text: str = Field(
        description="The exact fact text approved by the owner, at most 200 characters.",
        max_length=200,
        min_length=1,
    )
    created_at: int = Field(
        description="Unix epoch seconds when the fact was approved and saved.", le=4102444800, ge=0
    )
    source_patch_id: str = Field(
        default="",
        description="Patch identifier where the fact was suggested, or empty.",
        max_length=64,
    )
    from_outside: bool = Field(
        default=False,
        description="Whether the fact suggestion originated after outside text (008 R7).",
    )

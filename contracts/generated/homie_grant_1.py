"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Grant(BaseModel):
    "One wider yes for an installed item version and target."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.grant/1"] = Field(description="Message format identifier.")
    grant_id: str = Field(
        description="Unique identifier of this wider yes.", max_length=64, min_length=1
    )
    patch_id: str = Field(description="Patch this grant applies to.", max_length=64, min_length=1)
    item_id: str = Field(
        description="Installed item covered by this grant.", max_length=64, min_length=1
    )
    item_digest: str = Field(
        description="Digest of the installed item version reviewed when granted.",
        max_length=128,
        min_length=1,
    )
    target_digest: str = Field(
        description="Digest of the verified target; empty if nothing leaves.", max_length=128
    )
    ability_id: str = Field(
        description="Ability covered by this grant.", max_length=100, min_length=1
    )
    receiver: str = Field(
        description="Human-readable receiver name; empty when nothing leaves.", max_length=100
    )
    granted_by: str = Field(
        description="Verified caller who gave this wider yes.", max_length=64, min_length=1
    )
    granted_at: int = Field(
        description="Second when this wider yes was given.", le=4102444800, ge=0
    )
    ends_at: int = Field(
        description="Second when this wider yes ends; zero means until stopped.",
        le=4102444800,
        ge=0,
    )
    stopped: bool = Field(description="Whether this wider yes has been stopped.")
    patch_name: str = Field(
        default="",
        description="Server-filled name of the patch this grant covers; display only.",
        max_length=64,
    )

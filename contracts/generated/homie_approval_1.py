"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Approval(BaseModel):
    "One action a person is asked to approve, and their answer."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.approval/1"] = Field(description="Message format identifier.")
    approval_id: str = Field(
        description="Identifier of this request for a yes.", max_length=64, min_length=1
    )
    job_id: str = Field(description="Job that is waiting.", max_length=64, min_length=1)
    title: str = Field(
        description="What would be done, written by the harness.", max_length=200, min_length=1
    )
    receiver: str = Field(
        default="", description="Who would receive it; empty if nothing leaves.", max_length=100
    )
    details: str = Field(
        description="The exact details that would be used.", max_length=2000, min_length=1
    )
    undoable: bool = Field(description="Whether it can be undone afterwards.")
    expires_at: int = Field(
        description="Second after which the answer no longer counts.", le=4102444800, ge=0
    )
    decision: Literal["pending", "yes", "no"] = Field(
        default="pending", description="The person's answer."
    )
    offers: list[Literal["once", "until", "always"]] = Field(
        default=["once"],
        description="Which durations this person may choose for a yes.",
        max_length=3,
    )
    lasts: Literal["once", "until", "always"] = Field(
        default="once", description="How long the person's yes lasts."
    )
    until: int = Field(
        default=0,
        description="Second when a timed wider yes ends; zero when not timed.",
        le=4102444800,
        ge=0,
    )
    claim: bool = Field(
        default=False, description="Whether the person claims this shared-patch job to their phone."
    )
    patch_name: str = Field(
        default="",
        description="Server-filled name of the patch that asked; for display only.",
        max_length=64,
    )

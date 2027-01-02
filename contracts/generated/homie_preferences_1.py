"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PreferencesBindingsItem(BaseModel):
    "One preferred reference. Never itself a grant."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    slot: str = Field(
        description="Generic preference key.",
        max_length=64,
        min_length=1,
        pattern="^[a-zA-Z0-9_.-]+$",
    )
    reference: str = Field(
        description="Opaque resource reference without credentials.",
        max_length=64,
        min_length=1,
        pattern="^[a-zA-Z0-9_.-]+$",
    )


class Preferences(BaseModel):
    "One settings revision. Scope comes from the verified request."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.preferences/1"] = Field(description="Message format identifier.")
    revision: int = Field(
        description="Expected saved version. Zero for first use.", le=2147483647, ge=0
    )
    language: str = Field(
        default="",
        description="Preferred language or empty to inherit.",
        max_length=8,
        pattern="^([a-z]{2,3}(-[A-Za-z0-9]{2,4})?)?$",
    )
    bindings: list[PreferencesBindingsItem] = Field(
        default=[], description="Ordered choices by slot. An absent slot inherits.", max_length=32
    )
    outputs: list[Literal["speaker", "screen"]] = Field(
        default=[], description="Preferred working outputs, in order.", max_length=2
    )
    session_seconds: int = Field(
        default=0, description="Requested conversation limit. Zero means one job.", le=3600, ge=0
    )
    emergency_number: str = Field(
        default="",
        description="Admin emergency phone number for this scope; empty if unset.",
        max_length=32,
    )

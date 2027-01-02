"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PatchSettings(BaseModel):
    "All settings of one patch, as an admin chose them."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.patch-settings/1"] = Field(description="Message format identifier.")
    revision: int = Field(
        description="Goes up with each change. An older one is ignored.", le=2147483647, ge=1
    )
    name: str = Field(description="Name of the patch.", max_length=64, min_length=1)
    voice: bool = Field(description="Whether the patch may record and speak.")
    voice_leaves: bool = Field(
        description="Whether voice goes to a service outside. The patch shows it."
    )
    volume: int = Field(description="How loud, in percent.", le=100, ge=0)
    brightness: int = Field(description="How bright the screen is, in percent.", le=100, ge=0)
    language: str = Field(
        description="Language tag for the patch's own words.",
        max_length=8,
        min_length=2,
        pattern="^[a-z]{2,3}(-[A-Za-z0-9]{2,4})?$",
    )
    quiet_from: int = Field(description="Minute of the day when quiet hours start.", le=1439, ge=0)
    quiet_until: int = Field(
        description="Minute when they end. The same as the start means none.", le=1439, ge=0
    )
    idle: Literal["name", "clock", "list", "off"] = Field(
        description="What the screen shows when nobody uses it."
    )
    now: int = Field(
        default=0,
        description="Seconds since 1970 when sent, to set the clock. 0 is unknown.",
        le=4294967295,
        ge=0,
    )
    utc_offset: int = Field(
        default=0, description="Minutes that local time is ahead of UTC.", le=840, ge=-840
    )

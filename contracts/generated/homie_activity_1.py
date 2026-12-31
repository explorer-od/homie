"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ActivityEntriesItem(BaseModel):
    "One recorded action and its estimated rupee cost."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    entry_id: str = Field(
        description="Unique identifier for this activity entry.", max_length=64, min_length=1
    )
    timestamp: int = Field(
        description="Unix epoch seconds when the action completed.", le=4102444800, ge=0
    )
    summary: str = Field(
        description="Short description of what Homie did.", max_length=200, min_length=1
    )
    receiver: str = Field(
        default="", description="External destination if anything left, or empty.", max_length=100
    )
    cost_inr: float = Field(
        default=0, description="Estimated cost in rupees for this entry.", le=100000, ge=0
    )
    estimated: bool = Field(default=False, description="True when worst-case cost was booked.")
    words: str = Field(
        default="",
        description="Words sent out, shown only to the permitted viewer.",
        max_length=200,
    )


class Activity(BaseModel):
    "Daily household activity summary, rupee limits, and top-up."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.activity/1"] = Field(description="Message format identifier.")
    revision: int = Field(
        description="Expected saved limit revision. Zero for first use.", le=2147483647, ge=0
    )
    day: str = Field(
        default="",
        description="Calendar day in YYYY-MM-DD format or empty.",
        max_length=10,
        pattern="^([0-9]{4}-[0-9]{2}-[0-9]{2})?$",
    )
    daily_limit_inr: float = Field(
        default=50, description="Daily spending limit in rupees. Defaults to 50.", le=100000, ge=0
    )
    total_limit_inr: float = Field(
        default=0,
        description="Total spending limit in rupees. Zero means no total cap.",
        le=1000000,
        ge=0,
    )
    spent_today_inr: float = Field(
        default=0, description="Estimated rupees spent today.", le=1000000, ge=0
    )
    spent_total_inr: float = Field(
        default=0, description="Estimated total rupees spent.", le=10000000, ge=0
    )
    topup_today_inr: float = Field(
        default=0, description="Extra rupees added by an admin for today.", le=100000, ge=0
    )
    limit_reached: bool = Field(
        default=False, description="Whether the model is currently stopped at a limit."
    )
    entries: list[ActivityEntriesItem] = Field(
        default=[], description="Daily actions visible to this verified member.", max_length=200
    )

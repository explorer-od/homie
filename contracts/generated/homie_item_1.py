"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class ItemAbilitiesItemPhrasesItem(BaseModel):
    "One phrase template and its reply templates."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    language: Literal["en", "mr", "hi"] = Field(description="Language code for this phrase.")
    pattern: str = Field(
        description="Regular expression pattern with named captures.", max_length=200, min_length=1
    )
    reply_done: str = Field(
        default="", description="Reply template when the action succeeds.", max_length=200
    )
    reply_exists: str = Field(
        default="", description="Reply template when the entry already exists.", max_length=200
    )
    reply_failed: str = Field(
        default="", description="Reply template when saving fails.", max_length=200
    )


class ItemAbilitiesItem(BaseModel):
    "One ability offered by an item."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    id: str = Field(description="Unique identifier for the ability.", max_length=64, min_length=1)
    action: Literal["collection.add", "collection.list", "collection.undo"] = Field(
        description="Generic core action invoked by this ability."
    )
    collection: str = Field(
        default="", description="Target collection name in records.", max_length=64
    )
    dedupe: bool = Field(default=False, description="Whether duplicate entries are skipped.")
    phrases: list[ItemAbilitiesItemPhrasesItem] = Field(
        default=[],
        description="Known phrase templates for matching without a model.",
        max_length=64,
    )


class Item(BaseModel):
    "Manifest describing an installable item and its abilities."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.item/1"] = Field(description="Message format identifier.")
    id: str = Field(
        description="Unique identifier for this item.",
        max_length=64,
        min_length=1,
        pattern="^[a-z0-9][a-z0-9._-]*$",
    )
    kind: Literal["skill", "guide", "mcp", "pack", "part"] = Field(
        description="Category of installable item."
    )
    version: str = Field(description="Version string for this item.", max_length=32, min_length=1)
    title: str = Field(
        description="Human-readable name for this item.", max_length=80, min_length=1
    )
    needs_parts: list[Literal["mic", "speaker", "screen", "light", "button", "buzzer"]] = Field(
        default=[], description="Patch parts required to offer this item.", max_length=16
    )
    collections: list[Annotated[str, Field(max_length=64, min_length=1)]] = Field(
        default=[], description="Named record collections this item may touch.", max_length=16
    )
    forbidden_domains: list[Literal["equipment", "gas", "locks", "money"]] = Field(
        default=[], description="Forbidden physical or money domains if any.", max_length=4
    )
    abilities: list[ItemAbilitiesItem] = Field(
        default=[], description="Abilities declared by this item.", max_length=32
    )

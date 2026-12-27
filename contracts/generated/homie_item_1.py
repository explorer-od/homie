"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class ItemAbilitiesItemPhrasesItem(BaseModel):
    "One phrase template and its reply templates."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    language: str = Field(
        description="Language tag for this phrase.",
        max_length=8,
        min_length=2,
        pattern="^[a-z]{2,3}(-[A-Za-z0-9]{2,4})?$",
    )
    pattern: str = Field(
        description="Valid regex pattern checked and bounded on load.", max_length=200, min_length=1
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
    action: str = Field(
        description="Core action name; gate allows only known safe actions.",
        max_length=64,
        min_length=1,
        pattern="^[a-z][a-z0-9_]*\\.[a-z][a-z0-9_]*$",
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
    description: str = Field(
        default="", description="What the ability does, for the engine to read.", max_length=300
    )
    connection: str = Field(
        default="", description="Name of the configured tool server, if it uses one.", max_length=64
    )
    tool: str = Field(default="", description="Name of the tool on that server.", max_length=64)
    about: Literal["unstated", "person", "home"] = Field(
        default="unstated", description="Whose information it uses."
    )
    effect: Literal["unstated", "looks", "changes"] = Field(
        default="unstated", description="Whether it only looks or changes something."
    )
    leaves: Literal["unstated", "no", "yes"] = Field(
        default="unstated", description="Whether anything leaves the home."
    )
    receiver: str = Field(
        default="", description="Who receives what leaves the home.", max_length=100
    )
    undo: Literal["unstated", "yes", "no"] = Field(
        default="unstated", description="Whether a change can be undone."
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
    needs_parts: list[
        Annotated[str, Field(max_length=32, min_length=1, pattern="^[a-z][a-z0-9_-]*$")]
    ] = Field(default=[], description="Patch parts required to offer this item.", max_length=16)
    collections: list[Annotated[str, Field(max_length=64, min_length=1)]] = Field(
        default=[], description="Named record collections this item may touch.", max_length=16
    )
    abilities: list[ItemAbilitiesItem] = Field(
        default=[], description="Abilities declared by this item.", max_length=32
    )

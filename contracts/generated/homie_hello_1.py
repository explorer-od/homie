"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class HelloPartResultsItem(BaseModel):
    "One part and its result."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    part: str = Field(
        description="Hardware part name.", max_length=32, min_length=1, pattern="^[a-z][a-z0-9_-]*$"
    )
    result: Literal["works", "broken", "missing", "unconfirmed"] = Field(
        description="Unconfirmed needs a person to look or listen."
    )


class Hello(BaseModel):
    "Status message sent when a paired patch connects or changes."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.hello/1"] = Field(description="Message format identifier.")
    working_parts: list[
        Annotated[str, Field(max_length=32, min_length=1, pattern="^[a-z][a-z0-9_-]*$")]
    ] = Field(description="Parts currently working on the patch.", max_length=16, min_length=0)
    language: str = Field(
        default="en",
        description="Preferred reply language tag; server checks support.",
        max_length=8,
        min_length=2,
        pattern="^[a-z]{2,3}(-[A-Za-z0-9]{2,4})?$",
    )
    screen_width: int = Field(
        default=0, description="Dots across the screen. 0 means no screen.", le=1024, ge=0
    )
    screen_height: int = Field(
        default=0, description="Dots down the screen. 0 means no screen.", le=1024, ge=0
    )
    program: str = Field(
        default="",
        description="Version of the patch program. Empty when unstated.",
        max_length=32,
        pattern="^[A-Za-z0-9._+-]*$",
    )
    part_results: list[HelloPartResultsItem] = Field(
        default=[], description="What the patch found out about each part at start.", max_length=16
    )

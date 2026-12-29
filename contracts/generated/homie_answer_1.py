"""Made from a format file by tools/checks/formats.py. Do not edit."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Answer(BaseModel):
    "Outcome returned by the harness for one patch request."

    model_config = ConfigDict(extra="allow", strict=True, frozen=True, validate_default=True)

    format: Literal["homie.answer/1"] = Field(description="Message format identifier.")
    request_id: str = Field(
        description="Identifier of the request being answered.", max_length=64, min_length=1
    )
    status: Literal["done", "refused", "ask", "failed", "unsupported"] = Field(
        description="Outcome status for the request."
    )
    spoken: str = Field(default="", description="Short wording for a speaker.", max_length=300)
    shown: str = Field(default="", description="Wording to display on a screen.", max_length=2000)
    lines: list[Annotated[str, Field(max_length=200)]] = Field(
        default=[], description="Optional list lines for a screen.", max_length=100
    )
    signal: Literal["none", "ok", "ask", "error"] = Field(
        default="none", description="Signal pattern for a light or buzzer."
    )
    receipt_id: str = Field(
        default="", description="Receipt identifier for undoing a saved change.", max_length=64
    )
    language: str = Field(
        default="en",
        description="Language tag of the wording.",
        max_length=8,
        min_length=2,
        pattern="^[a-z]{2,3}(-[A-Za-z0-9]{2,4})?$",
    )
    waiting: bool = Field(default=False, description="True while a person's yes is still awaited.")
    conversation_id: str = Field(
        default="",
        description="Opaque conversation reference. It grants no access.",
        max_length=64,
        pattern="^[A-Za-z0-9_-]*$",
    )
    question_id: str = Field(
        default="",
        description="Question being asked or answered. Empty for ordinary turns.",
        max_length=64,
        pattern="^[A-Za-z0-9_-]*$",
    )

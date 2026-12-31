"""Stub for CON-10 red commit."""

from collections.abc import Mapping


class FieldValidationError(ValueError):
    """Stub."""


class ToolInputSchema:
    """Stub."""

    @classmethod
    def from_json_schema(cls, tool_id: str, schema: Mapping[str, object]) -> "ToolInputSchema":
        raise NotImplementedError


def apply_field_value(*args: object, **kwargs: object) -> dict[str, object]:
    raise NotImplementedError


def argument_digest(*args: object, **kwargs: object) -> str:
    raise NotImplementedError


def correct_field(*args: object, **kwargs: object) -> tuple[dict[str, object], bool]:
    raise NotImplementedError


def missing_fields(*args: object, **kwargs: object) -> tuple[object, ...]:
    raise NotImplementedError


def next_question(*args: object, **kwargs: object) -> object:
    raise NotImplementedError


class StructuredDraft:
    """Stub."""

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise NotImplementedError


class StructuredDraftStore:
    """Stub."""

    def __init__(self, *args: object, **kwargs: object) -> None:
        raise NotImplementedError

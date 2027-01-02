"""The C header for one message format: its names, limits and fixed values."""

from typing import Any


class SchemaError(ValueError):
    """A format file says something we can't turn into checked code."""


def make(prefix: str, schema: dict[str, Any]) -> str:
    """The header for one format file. Every name in it starts with the prefix."""
    return f"{prefix}{len(schema)}"

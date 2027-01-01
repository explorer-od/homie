"""Stub for red: commit."""

from collections.abc import Sequence


def normalize_units(units: Sequence[str] | None) -> tuple[str, ...]:
    """Stub."""
    raise NotImplementedError


def replace_quantity_in_text(
    text: str, raw: str, *, units: Sequence[str] | None = None
) -> str | None:
    """Stub."""
    raise NotImplementedError

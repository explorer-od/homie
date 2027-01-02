"""Generic skill-declared numeric and unit matching for clarification replies (016 R5)."""

import re
from collections.abc import Sequence

_BARE_NUMBER_RE = re.compile(r"\b\d+\b")


def normalize_units(units: Sequence[str] = ()) -> tuple[str, ...]:
    """Return deduplicated, non-empty, sorted unit tokens declared by skills."""
    cleaned = {u.strip().lower() for u in units if u.strip()}
    return tuple(sorted(cleaned, key=lambda item: (-len(item), item)))


def compile_quantity_regex(units: Sequence[str] = ()) -> re.Pattern[str]:
    """Build a case-insensitive matcher for declared skill units (or bare numbers only)."""
    cleaned = normalize_units(units)
    if not cleaned:
        return _BARE_NUMBER_RE
    escaped = "|".join(re.escape(u) for u in cleaned)
    return re.compile(rf"\b\d+\s*(?:{escaped})\b|\b\d+\b", re.IGNORECASE)


def matches_quantity(clean: str, units: Sequence[str] = ()) -> bool:
    """Whether ``clean`` is a valid quantity reply under declared ``units``."""
    return bool(compile_quantity_regex(units).fullmatch(clean))


def quantity_fields(
    text: str, reply_clean: str = "", units: Sequence[str] = ()
) -> list[re.Match[str]]:
    """Find replaceable quantity spans in ``text`` under declared ``units``."""
    matches = list(compile_quantity_regex(units).finditer(text))
    return [m for m in matches if not m.group().isdigit()] or (
        matches if reply_clean.isdigit() else []
    )

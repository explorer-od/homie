"""Stub for red: commit."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ScheduledItem:
    """Stub."""

    schedule_id: str
    label: str
    due_at: float
    created_at: float
    patch_id: str = ""
    delivered: bool = False
    cancelled: bool = False
    late: bool = False


class ClockScheduler:
    """Stub."""

    def __init__(self, records: object, clock: object) -> None:
        raise NotImplementedError


def parse_duration_spec(spec: str) -> tuple[int, str] | None:
    """Stub."""
    raise NotImplementedError

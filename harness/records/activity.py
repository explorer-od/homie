"""Stub for CON-10 red commit."""

from dataclasses import dataclass

from harness.records.service import RecordsService

DEFAULT_DAILY_LIMIT_INR = 50.0


class InvalidActivityError(ValueError):
    """Invalid activity input."""


@dataclass(frozen=True)
class ActivityLedger:
    """Stub ledger."""

    records: RecordsService
    home: str

    def read_day(self, day: str, *, viewer: str = "") -> object:
        raise NotImplementedError

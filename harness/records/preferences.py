"""Versioned settings in the existing home store (REC-1, REC-2)."""

from dataclasses import dataclass

from contracts.generated.homie_preferences_1 import Preferences
from harness.records.service import RecordsService


class InvalidPreferencesError(ValueError):
    """Invalid or ambiguous settings cannot be applied."""


@dataclass(frozen=True)
class SettingsRecord:
    """One server-selected scope. Membership is a stable reference, never a display name."""

    records: RecordsService
    home: str
    membership: str | None

    def read(self) -> Preferences:
        """Read the current revision or defaults for an untouched scope."""
        raise NotImplementedError

    def save(self, edit: Preferences) -> bool:
        """Replace one expected revision. False requires a fresh read."""
        raise NotImplementedError

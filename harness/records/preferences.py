"""Versioned settings in the existing home store (REC-1, REC-2)."""

from dataclasses import dataclass

from contracts.generated.homie_preferences_1 import Preferences
from harness.ports.errors import StorageError
from harness.records.service import RecordsService


class InvalidPreferencesError(ValueError):
    """Invalid or ambiguous settings cannot be applied."""


@dataclass(frozen=True)
class SettingsRecord:
    """One server-selected scope. Membership is a stable reference, never a display name."""

    records: RecordsService
    home: str
    membership: str | None

    def _key(self) -> str:
        if not self.home.strip() or (self.membership is not None and not self.membership.strip()):
            message = "missing settings scope"
            raise InvalidPreferencesError(message)
        return "family" if self.membership is None else f"member:{self.membership}"

    def _snapshot(self) -> tuple[str | None, Preferences]:
        raw = self.records.get_kv(self.home, "preferences", self._key())
        if raw is None:
            return None, Preferences(format="homie.preferences/1", revision=0)
        try:
            saved = Preferences.model_validate_json(raw)
            _validate(saved)
        except ValueError:
            message = "unreadable settings"
            raise StorageError(message) from None
        return raw, saved

    def read(self) -> Preferences:
        """Read the current revision or defaults for an untouched scope."""
        return self._snapshot()[1]

    def save(self, edit: Preferences) -> bool:
        """Replace one expected revision. False requires a fresh read."""
        raw, current = self._snapshot()
        if current.revision != edit.revision:
            return False
        # Validate again after decoding. Nested lists can change on a frozen model.
        data = edit.model_dump()
        data["revision"] = current.revision + 1
        updated = Preferences.model_validate(data)
        _validate(updated)
        return self.records.put_kv_if(
            self.home, "preferences", self._key(), raw, updated.model_dump_json()
        )


def _validate(settings: Preferences) -> None:
    slots = {choice.slot for choice in settings.bindings}
    if (
        settings.model_extra
        or any(choice.model_extra for choice in settings.bindings)
        or len(slots) != len(settings.bindings)
        or len(set(settings.outputs)) != len(settings.outputs)
    ):
        message = "unknown field or duplicate preference"
        raise InvalidPreferencesError(message)

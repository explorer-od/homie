"""ToolPort wrapper and data types for EnvironmentService."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from contracts.generated.homie_preferences_1 import Preferences
from harness.gate.environment import Binding
from harness.ports.tools import ToolPort

EditStatus = Literal["saved", "conflict", "forbidden", "invalid"]
SettingsScope = Literal["family", "personal"]
DEFAULT_SESSION_S = 300.0
MAX_SESSION_S = 3600.0
EDIT_ERRORS: dict[EditStatus, str] = {
    "forbidden": "You cannot change these settings.",
    "conflict": "Settings changed elsewhere. Please reload and try again.",
    "invalid": "Those settings are not valid.",
}
SESSION_ENDED = "Personal session ended. Please start again."
CLAIMANT_ONLY = "Only the claiming phone may continue this personal job."


@dataclass(frozen=True)
class PersonalSession:
    """One phone-verified personal session bound to a home, patch, job and generation."""

    home_id: str
    patch_id: str
    phone_id: str
    membership: str
    person: str
    expires_at: float
    single_job: bool = True
    job_id: str = ""
    generation: int = 0


@dataclass(frozen=True)
class ResolveOptions:
    """Verified caller permissions and optional explicit target for binding resolution."""

    permitted: frozenset[Binding]
    explicit: Binding | None = None
    personal_job: bool = False
    job_id: str = ""


def slot_binding(home_id: str, membership: str, prefs: Preferences, slot: str) -> Binding | None:
    """Return the Binding for ``slot`` inside ``prefs``, or None."""
    for item in prefs.bindings:
        if item.slot == slot:
            return Binding(home=home_id, membership=membership, reference=item.reference)
    return None


class BoundTools(ToolPort):
    """Routes ToolPort calls to the permitted destination selected for the active request."""

    def __init__(self, inner: ToolPort, resolve: Callable[[str], str]) -> None:
        self._inner = inner
        self._resolve = resolve

    def target_digest(self, connection: str, *, deadline_s: float) -> str:
        """Delegate target digest lookup to the resolved permitted connection."""
        return self._inner.target_digest(self._resolve(connection), deadline_s=deadline_s)

    def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
        """Delegate tool invocation to the resolved permitted connection."""
        return self._inner.call(self._resolve(connection), tool, value, deadline_s=deadline_s)

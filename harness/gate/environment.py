"""Choose a permitted binding from verified facts. Never issue an action approval."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Binding:
    """A reviewed resource in a specific home. Empty membership means family."""

    home: str
    membership: str
    reference: str


@dataclass(frozen=True)
class Access:
    """Trusted current snapshot for one job, supplied by the server on every decision."""

    home: str
    permitted: frozenset[Binding]
    membership: str = ""
    assigned: frozenset[str] = frozenset()
    personal_patch: bool = False
    personal_job: bool = False


@dataclass(frozen=True)
class Selection:
    """Where a preference came from, or why there is no usable destination."""

    source: Literal["explicit", "personal", "family", "ask", "deny"]
    binding: Binding | None = None


def select_binding(
    access: Access,
    *,
    family: Binding | None = None,
    personal: Binding | None = None,
    explicit: Binding | None = None,
) -> Selection:
    """Select one candidate without trying another account on denial."""
    raise NotImplementedError

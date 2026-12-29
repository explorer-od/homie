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
    member = access.membership
    if not access.home.strip() or not _current(access):
        return Selection("deny")
    if explicit is not None:
        chosen = Selection("explicit", explicit)
    elif member and personal is not None:
        if personal.membership != member:
            return Selection("deny")
        chosen = Selection("personal", personal)
    elif family is not None:
        if family.membership:
            return Selection("deny")
        chosen = Selection("family", family)
    else:
        return Selection("ask")
    resource = chosen.binding
    if (
        resource is None
        or not resource.reference.strip()
        or resource.home != access.home
        or resource.membership not in ("", member)
        or resource not in access.permitted
    ):
        return Selection("deny")
    return chosen


def _current(access: Access) -> bool:
    if not access.membership:
        return not (access.personal_job or access.personal_patch)
    if not access.membership.strip():
        return False
    if access.personal_patch:
        return access.assigned == frozenset({access.membership})
    return access.membership in access.assigned

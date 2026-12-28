"""Who may answer, how long a yes may last, and what a wider yes covers. Stores nothing."""

from dataclasses import dataclass
from typing import Literal

from contracts.generated.homie_grant_1 import Grant

Length = Literal["once", "until", "always"]
LAST_SECOND = 4102444800


@dataclass(frozen=True)
class PatchOwners:
    """Whose the asking patch is, and who set up the home."""

    personal: bool
    people: tuple[str, ...]
    admin: str


@dataclass(frozen=True)
class AskedFrom:
    """What is known about the asking patch. With nothing known, no wider yes counts."""

    patch_id: str = ""
    # The verified destination; empty when nothing leaves.
    target_digest: str = ""
    owners: PatchOwners | None = None
    # Only the asking home's: a grant names no home.
    grants: tuple[Grant, ...] = ()


UNKNOWN = AskedFrom()


@dataclass(frozen=True)
class Answer:
    """Who said yes, and for how long."""

    person: str
    lasts: Length
    until: int = 0

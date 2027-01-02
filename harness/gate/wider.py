"""Who may answer, how long a yes may last, and what a wider yes covers. Stores nothing."""

from dataclasses import dataclass
from typing import Literal

from contracts.generated.homie_grant_1 import Grant
from contracts.generated.homie_item_1 import ItemAbilitiesItem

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


def may_answer(person: str, owners: PatchOwners) -> bool:
    """A personal patch's person answers; a shared patch's named people and the admin (R3)."""
    admin_of_shared = not owners.personal and person == owners.admin
    return bool(person) and (person in owners.people or admin_of_shared)


def may_widen(person: str, owners: PatchOwners) -> bool:
    """The admin for a shared patch, and the person for their own (R4)."""
    return may_answer(person, owners) and (owners.personal or person == owners.admin)


def leaves(ability: ItemAbilitiesItem) -> bool:
    """Whether words could leave the home. Not saying counts as leaving."""
    return ability.leaves != "no" or bool(ability.receiver)


def says_enough(ability: ItemAbilitiesItem) -> bool:
    """An outside tool that leaves something unsaid takes no wider yes."""
    facts = (ability.about, ability.effect, ability.leaves)
    return ability.action != "tool.call" or "unstated" not in facts


def is_current(grant: Grant, owners: PatchOwners, now_s: float) -> bool:
    """Not stopped, not over, and given by somebody who could still give it."""
    running = grant.ends_at == 0 or now_s < grant.ends_at
    return running and not grant.stopped and may_widen(grant.granted_by, owners)

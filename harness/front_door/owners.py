"""Who the phones of a home belong to, and who owns each patch. It records and decides nothing."""

import json
from collections.abc import Mapping, Set
from dataclasses import dataclass
from typing import cast

from harness.records.service import RecordsService

OWNERS = "owners"
ADMIN, LONGEST = "admin", 64
"""The name of whoever set up the home, and the longest name a member may have."""
Memberships = Mapping[str, Set[str]]
"""Everybody with a phone, with the memberships of their phones."""


class OwnerError(ValueError):
    """A name or an owner that the home can't have."""


@dataclass(frozen=True)
class Ownership:
    """A patch is one person's, or shared by the people named."""

    personal: bool
    people: tuple[str, ...]


NOBODY = Ownership(personal=False, people=())
"""A patch that nobody has set up: shared by nobody."""


def check_member(name: str) -> None:
    """A member's name is theirs alone, and fits on one line."""
    if name != name.strip() or not name.isprintable() or len(name) > LONGEST or name == ADMIN:
        raise OwnerError("a member needs a name of their own, on one line, of up to 64 letters")


class Owners:
    """The owner of each patch, in the home's own records."""

    def __init__(self, records: RecordsService) -> None:
        self._records = records

    def ownership(self, home_id: str, patch_id: str, known: Memberships) -> Ownership:
        """Whose a patch is. A name counts only with the membership it was given to."""
        raw = self._records.get_kv(home_id, OWNERS, patch_id)
        if raw is None:
            return NOBODY
        saved = json.loads(raw)
        # Before memberships only names were kept. Nobody can tell whose they are now.
        named: object = saved["people"]
        given = cast("dict[str, list[str]]", named) if isinstance(named, dict) else {}
        people = [name for name, ids in given.items() if known.get(name, set()) & set(ids)]
        return Ownership(saved["personal"] is True, tuple(sorted(people)))

    def give(self, home_id: str, patch_id: str, wanted: Ownership, known: Memberships) -> None:
        """Record who owns a patch that the caller has found to be one."""
        named = sorted(set(wanted.people))
        if wanted.personal and len(named) != 1:
            raise OwnerError("a personal patch is one person's")
        if not set(named) <= set(known):
            raise OwnerError("only somebody with a phone in this home can be named")
        people = {name: sorted(known[name]) for name in named}
        saved = json.dumps({"personal": wanted.personal, "people": people})
        self._records.put_kv(home_id, OWNERS, patch_id, saved)

    def forget(self, home_id: str, patch_id: str) -> None:
        """A removed patch is nobody's."""
        self._records.delete_kv(home_id, OWNERS, patch_id)

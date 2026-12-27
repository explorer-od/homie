"""Who the phones of a home belong to, and who owns each patch. It records and decides nothing."""

import json
from collections.abc import Sequence
from dataclasses import dataclass

from harness.records.service import RecordsService

PEOPLE, OWNERS = "people", "owners"
ADMIN, LONGEST = "admin", 64
"""The name of whoever set up the home, and the longest name a member may have."""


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
    """The people of each home and the owner of each patch, in the home's own records."""

    def __init__(self, records: RecordsService) -> None:
        self._records = records

    def people(self, home_id: str) -> tuple[str, ...]:
        """Everybody who has been given a phone in the home."""
        raw = self._records.get_kv(home_id, PEOPLE, PEOPLE)
        return () if raw is None else tuple(str(p) for p in json.loads(raw))

    def add(self, home_id: str, person: str) -> None:
        """Remember somebody of the home. The caller holds the lock that keeps two writes apart."""
        known = self.people(home_id)
        if person not in known:
            self._records.put_kv(home_id, PEOPLE, PEOPLE, json.dumps(sorted((*known, person))))

    def ownership(self, home_id: str, patch_id: str) -> Ownership:
        """Whose a patch is."""
        raw = self._records.get_kv(home_id, OWNERS, patch_id)
        if raw is None:
            return NOBODY
        saved = json.loads(raw)
        return Ownership(saved["personal"] is True, tuple(str(p) for p in saved["people"]))

    def give(self, home_id: str, patch_id: str, people: Sequence[str], *, personal: bool) -> None:
        """Record who owns a patch that the caller has found to be one."""
        named = sorted(set(people))
        if personal and len(named) != 1:
            raise OwnerError("a personal patch is one person's")
        if not set(named) <= set(self.people(home_id)):
            raise OwnerError("only somebody with a phone in this home can be named")
        saved = json.dumps({"personal": personal, "people": named})
        self._records.put_kv(home_id, OWNERS, patch_id, saved)

    def forget(self, home_id: str, patch_id: str) -> None:
        """A removed patch is nobody's."""
        self._records.delete_kv(home_id, OWNERS, patch_id)

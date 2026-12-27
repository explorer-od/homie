"""Who the phones of a home belong to, and who owns each patch. It records and decides nothing."""

from dataclasses import dataclass


class OwnerError(ValueError):
    """A name or an owner that the home can't have."""


@dataclass(frozen=True)
class Ownership:
    """A patch is one person's, or shared by the people named."""

    personal: bool
    people: tuple[str, ...]


NOBODY = Ownership(personal=False, people=())
"""A patch that nobody has set up: shared by nobody."""

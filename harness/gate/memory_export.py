"""Pure R9 provider export consent policy for remembered talk and facts (Spec 008 T03)."""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class ExportGrant:
    """One verified provider export consent grant for remembered context (008 R9)."""

    grant_id: str
    home_id: str
    data_class: str
    owner_scope: str
    owner: str
    provider_receiver: str
    granted_by: str
    granted_at: int
    ends_at: int
    stopped: bool = False


@dataclass(frozen=True)
class ExportCheck:
    """Context evaluated before exporting remembered talk or facts to an online provider."""

    home_id: str
    data_class: str
    owner_scope: str
    owner: str
    provider_receiver: str
    now_s: int


def check_memory_export(req: ExportCheck, grants: Sequence[ExportGrant]) -> bool:
    """Return True only when an active, non-revoked grant covers this exact export (008 R9)."""
    if not req.provider_receiver:
        return False
    for grant in grants:
        if grant.stopped:
            continue
        if req.now_s < grant.granted_at:
            continue
        if grant.ends_at < 0:
            continue
        if grant.ends_at > 0 and req.now_s >= grant.ends_at:
            continue
        if (
            grant.home_id == req.home_id
            and grant.data_class == req.data_class
            and grant.owner_scope == req.owner_scope
            and grant.owner == req.owner
            and grant.provider_receiver == req.provider_receiver
        ):
            return True
    return False


def can_manage_export(*, actor: str, is_admin: bool, owner_scope: str, owner: str) -> bool:
    """Admin-only for shared talk/facts; each person for their own personal talk/facts (008 R9)."""
    if not actor:
        return False
    if owner_scope == "shared":
        return is_admin
    return owner_scope == "personal" and actor == owner

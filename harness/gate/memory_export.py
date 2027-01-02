"""Stub for red commit (008/T03)."""

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class ExportGrant:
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
    home_id: str
    data_class: str
    owner_scope: str
    owner: str
    provider_receiver: str
    now_s: int


def check_memory_export(req: ExportCheck, grants: Sequence[ExportGrant]) -> bool:
    raise NotImplementedError


def can_manage_export(*, actor: str, is_admin: bool, owner_scope: str, owner: str) -> bool:
    raise NotImplementedError

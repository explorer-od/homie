"""Durable encrypted R9 export grant storage with permanent provider-switch invalidation."""

import json
from dataclasses import asdict, dataclass
from typing import cast

from harness.ports.errors import StorageError
from harness.records.service import RecordsService

_EXPORT_NS = "memory_export_grants"
_INDEX_KEY = "_index"
_PROVIDER_KEY = "_active_provider"
_TRIES = 20


@dataclass(frozen=True)
class StoredExportGrant:
    """One persisted R9 provider export consent grant."""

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


def _decode_grant(raw: str) -> StoredExportGrant:
    d = cast("dict[str, object]", json.loads(raw))
    return StoredExportGrant(
        grant_id=str(d["grant_id"]),
        home_id=str(d["home_id"]),
        data_class=str(d["data_class"]),
        owner_scope=str(d["owner_scope"]),
        owner=str(d["owner"]),
        provider_receiver=str(d["provider_receiver"]),
        granted_by=str(d["granted_by"]),
        granted_at=int(cast("int", d["granted_at"])),
        ends_at=int(cast("int", d["ends_at"])),
        stopped=bool(d.get("stopped", False)),
    )


class ExportGrantStore:
    """Stores R9 export grants encrypted per home and invalidates permanently on provider swap."""

    def __init__(self, records: RecordsService) -> None:
        self._records = records

    def _ids(self, home_id: str) -> list[str]:
        raw = self._records.get_kv(home_id, _EXPORT_NS, _INDEX_KEY)
        return cast("list[str]", json.loads(raw)) if raw else []

    def save_grant(self, grant: StoredExportGrant) -> None:
        """Persist one export grant atomically; a concurrent revocation always wins (008 R9)."""
        payload = json.dumps(asdict(grant))
        for _ in range(_TRIES):
            existing = self._records.get_kv(grant.home_id, _EXPORT_NS, grant.grant_id)
            if existing is not None and _decode_grant(existing).stopped:
                return
            if self._records.put_kv_if(
                grant.home_id, _EXPORT_NS, grant.grant_id, existing, payload
            ):
                ids = self._ids(grant.home_id)
                if grant.grant_id not in ids:
                    ids.append(grant.grant_id)
                    self._records.put_kv(grant.home_id, _EXPORT_NS, _INDEX_KEY, json.dumps(ids))
                return
        raise StorageError("export grant kept changing during save")

    def list_grants(self, home_id: str) -> list[StoredExportGrant]:
        """Return every stored export grant for ``home_id``."""
        found: list[StoredExportGrant] = []
        for gid in self._ids(home_id):
            raw = self._records.get_kv(home_id, _EXPORT_NS, gid)
            if raw is not None:
                found.append(_decode_grant(raw))
        return found

    def revoke_grant(self, home_id: str, grant_id: str) -> bool:
        """Permanently stop ``grant_id`` atomically in encrypted storage."""
        for _ in range(_TRIES):
            raw = self._records.get_kv(home_id, _EXPORT_NS, grant_id)
            if raw is None:
                return False
            data = cast("dict[str, object]", json.loads(raw))
            data["stopped"] = True
            if self._records.put_kv_if(home_id, _EXPORT_NS, grant_id, raw, json.dumps(data)):
                return True
        raise StorageError("export grant kept changing during revoke")

    def record_provider(self, home_id: str, provider_receiver: str) -> int:
        """Revoke prior grants BEFORE updating active provider so retries finish safely (R9)."""
        previous = self._records.get_kv(home_id, _EXPORT_NS, _PROVIDER_KEY)
        switched = previous is not None and previous != provider_receiver
        revoked = 0
        for grant in self.list_grants(home_id):
            if not grant.stopped and (switched or grant.provider_receiver != provider_receiver):
                self.revoke_grant(home_id, grant.grant_id)
                revoked += 1
        self._records.put_kv(home_id, _EXPORT_NS, _PROVIDER_KEY, provider_receiver)
        return revoked

    def forget_home(self, home_id: str) -> None:
        """Remove all export grants and provider tracking for an erased home."""
        for gid in self._ids(home_id):
            self._records.delete_kv(home_id, _EXPORT_NS, gid)
        self._records.delete_kv(home_id, _EXPORT_NS, _INDEX_KEY)
        self._records.delete_kv(home_id, _EXPORT_NS, _PROVIDER_KEY)

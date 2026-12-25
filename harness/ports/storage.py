"""Storage port and in-memory fake (PRT-1, PRT-2)."""

from dataclasses import dataclass
from typing import Protocol

from harness.ports.errors import (
    PortError,
    PortTimeoutError,
    StorageCorruptError,
    StorageError,
    StorageFullError,
)


@dataclass(frozen=True)
class AppendRequest:
    """Parameters for appending one entry to a collection."""

    collection: str
    value: str
    dedupe: bool
    receipt_id: str
    now_s: float


@dataclass(frozen=True)
class EditRequest:
    """Parameters for editing an existing entry."""

    collection: str
    entry_id: str
    new_value: str
    now_s: float


@dataclass(frozen=True)
class StoredEntry:
    """One stored entry in a home collection."""

    entry_id: str
    collection: str
    value: str
    receipt_id: str
    created_at: float
    modified_at: float


@dataclass(frozen=True)
class WriteOutcome:
    """Result of appending an entry to a collection."""

    added: bool
    entry_id: str
    receipt_id: str


@dataclass(frozen=True)
class UndoOutcome:
    """Result of undoing an entry by receipt."""

    undone: bool
    reason: str


@dataclass(frozen=True)
class AuditEvent:
    """One non-private audit log event."""

    event_id: str
    event_type: str
    detail: str
    created_at: float


class StorePort(Protocol):
    """Per-home isolated storage interface."""

    ERRORS: tuple[type[PortError], ...] = (
        StorageError,
        StorageFullError,
        StorageCorruptError,
        PortTimeoutError,
    )

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome: ...

    def list_entries(
        self, home_id: str, collection: str, *, deadline_s: float
    ) -> list[StoredEntry]: ...

    def edit_entry(self, home_id: str, request: EditRequest, *, deadline_s: float) -> bool: ...

    def undo_entry(
        self,
        home_id: str,
        receipt_id: str,
        *,
        now_s: float,
        max_age_s: float,
        deadline_s: float,
    ) -> UndoOutcome: ...

    def put_kv(
        self, home_id: str, namespace: str, key: str, value: str, *, deadline_s: float
    ) -> None: ...

    def get_kv(
        self, home_id: str, namespace: str, key: str, *, deadline_s: float
    ) -> str | None: ...

    def delete_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> bool: ...

    def log_event(
        self, home_id: str, event_type: str, detail: str, *, now_s: float, deadline_s: float
    ) -> None: ...

    def read_events(self, home_id: str, *, deadline_s: float) -> list[AuditEvent]: ...


class FakeStore:
    """In-memory per-home isolated fake storage."""

    ERRORS: tuple[type[PortError], ...] = StorePort.ERRORS

    def __init__(self) -> None:
        self.fail_full = False
        self.fail_timeout = False
        self._entries: dict[str, list[StoredEntry]] = {}
        self._kv: dict[str, dict[tuple[str, str], str]] = {}
        self._events: dict[str, list[AuditEvent]] = {}
        self._seq = 0

    def _guard(self, deadline_s: float, *, writing: bool = False) -> None:
        if deadline_s <= 0 or self.fail_timeout:
            raise PortTimeoutError("storage deadline exceeded")
        if writing and self.fail_full:
            raise StorageFullError("storage is full")

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        self._guard(deadline_s, writing=True)
        bucket = self._entries.setdefault(home_id, [])
        for existing in bucket:
            if existing.receipt_id == request.receipt_id:
                return WriteOutcome(
                    added=False, entry_id=existing.entry_id, receipt_id=existing.receipt_id
                )
            same_col = existing.collection == request.collection
            if (
                request.dedupe
                and same_col
                and existing.value.casefold() == request.value.casefold()
            ):
                return WriteOutcome(
                    added=False, entry_id=existing.entry_id, receipt_id=existing.receipt_id
                )
        self._seq += 1
        entry_id = f"e-{self._seq}"
        entry = StoredEntry(
            entry_id=entry_id,
            collection=request.collection,
            value=request.value,
            receipt_id=request.receipt_id,
            created_at=request.now_s,
            modified_at=request.now_s,
        )
        bucket.append(entry)
        return WriteOutcome(added=True, entry_id=entry_id, receipt_id=request.receipt_id)

    def list_entries(
        self, home_id: str, collection: str, *, deadline_s: float
    ) -> list[StoredEntry]:
        self._guard(deadline_s)
        return [e for e in self._entries.get(home_id, []) if e.collection == collection]

    def edit_entry(self, home_id: str, request: EditRequest, *, deadline_s: float) -> bool:
        self._guard(deadline_s, writing=True)
        bucket = self._entries.get(home_id, [])
        for idx, entry in enumerate(bucket):
            if entry.collection == request.collection and entry.entry_id == request.entry_id:
                bucket[idx] = StoredEntry(
                    entry_id=entry.entry_id,
                    collection=entry.collection,
                    value=request.new_value,
                    receipt_id=entry.receipt_id,
                    created_at=entry.created_at,
                    modified_at=request.now_s,
                )
                return True
        return False

    def undo_entry(
        self,
        home_id: str,
        receipt_id: str,
        *,
        now_s: float,
        max_age_s: float,
        deadline_s: float,
    ) -> UndoOutcome:
        self._guard(deadline_s, writing=True)
        bucket = self._entries.get(home_id, [])
        for idx, entry in enumerate(bucket):
            if entry.receipt_id != receipt_id:
                continue
            if now_s - entry.created_at > max_age_s:
                return UndoOutcome(undone=False, reason="expired")
            if entry.modified_at != entry.created_at:
                return UndoOutcome(undone=False, reason="changed")
            bucket.pop(idx)
            return UndoOutcome(undone=True, reason="removed")
        return UndoOutcome(undone=False, reason="missing")

    def put_kv(
        self, home_id: str, namespace: str, key: str, value: str, *, deadline_s: float
    ) -> None:
        self._guard(deadline_s, writing=True)
        self._kv.setdefault(home_id, {})[namespace, key] = value

    def get_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> str | None:
        self._guard(deadline_s)
        return self._kv.get(home_id, {}).get((namespace, key))

    def delete_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> bool:
        self._guard(deadline_s, writing=True)
        return self._kv.get(home_id, {}).pop((namespace, key), None) is not None

    def log_event(
        self, home_id: str, event_type: str, detail: str, *, now_s: float, deadline_s: float
    ) -> None:
        self._guard(deadline_s, writing=True)
        self._seq += 1
        event = AuditEvent(
            event_id=f"ev-{self._seq}", event_type=event_type, detail=detail, created_at=now_s
        )
        self._events.setdefault(home_id, []).append(event)

    def read_events(self, home_id: str, *, deadline_s: float) -> list[AuditEvent]:
        self._guard(deadline_s)
        return list(self._events.get(home_id, []))

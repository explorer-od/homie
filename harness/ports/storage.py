"""Storage port and fake (stub for red commit)."""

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

    def delete_kv(
        self, home_id: str, namespace: str, key: str, *, deadline_s: float
    ) -> bool: ...

    def log_event(
        self, home_id: str, event_type: str, detail: str, *, now_s: float, deadline_s: float
    ) -> None: ...

    def read_events(self, home_id: str, *, deadline_s: float) -> list[AuditEvent]: ...


class FakeStore:
    """In-memory fake storage (stub)."""

    ERRORS: tuple[type[PortError], ...] = StorePort.ERRORS

    def __init__(self) -> None:
        self.fail_full = False
        self.fail_timeout = False

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        raise NotImplementedError

    def list_entries(
        self, home_id: str, collection: str, *, deadline_s: float
    ) -> list[StoredEntry]:
        raise NotImplementedError

    def edit_entry(self, home_id: str, request: EditRequest, *, deadline_s: float) -> bool:
        raise NotImplementedError

    def undo_entry(
        self,
        home_id: str,
        receipt_id: str,
        *,
        now_s: float,
        max_age_s: float,
        deadline_s: float,
    ) -> UndoOutcome:
        raise NotImplementedError

    def put_kv(
        self, home_id: str, namespace: str, key: str, value: str, *, deadline_s: float
    ) -> None:
        raise NotImplementedError

    def get_kv(
        self, home_id: str, namespace: str, key: str, *, deadline_s: float
    ) -> str | None:
        raise NotImplementedError

    def delete_kv(
        self, home_id: str, namespace: str, key: str, *, deadline_s: float
    ) -> bool:
        raise NotImplementedError

    def log_event(
        self, home_id: str, event_type: str, detail: str, *, now_s: float, deadline_s: float
    ) -> None:
        raise NotImplementedError

    def read_events(self, home_id: str, *, deadline_s: float) -> list[AuditEvent]:
        raise NotImplementedError

"""The requests a store takes and the records it gives back (PRT-1)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class AppendRequest:
    """Parameters for appending one entry to a collection."""

    collection: str
    value: str
    dedupe: bool
    receipt_id: str
    now_s: float
    audit_event: tuple[str, str] | None = None


@dataclass(frozen=True)
class EditRequest:
    """Parameters for editing an existing entry with optional revision guard."""

    collection: str
    entry_id: str
    new_value: str
    now_s: float
    audit_event: tuple[str, str] | None = None
    expected_revision: int | None = None


@dataclass(frozen=True)
class UndoRequest:
    """Parameters for undoing an entry with optional collection scope and atomic audit."""

    receipt_id: str
    now_s: float
    max_age_s: float
    collection: str = ""
    audit_event: tuple[str, str] | None = None


@dataclass(frozen=True)
class DeleteRequest:
    """One entry deletion with optional revision guard and atomic audit line."""

    collection: str
    entry_id: str
    now_s: float
    audit_event: tuple[str, str] | None = None
    expected_revision: int | None = None


@dataclass(frozen=True)
class ClearRequest:
    """Clear all entries in one collection in one atomic write with its audit line."""

    collection: str
    now_s: float
    audit_event: tuple[str, str] | None = None


@dataclass(frozen=True)
class PutIfRequest:
    """One setting to write only over the value the writer read (None: no value yet)."""

    namespace: str
    key: str
    expected: str | None
    value: str


@dataclass(frozen=True)
class StoredEntry:
    """One stored entry in a home collection."""

    entry_id: str
    collection: str
    value: str
    receipt_id: str
    created_at: float
    modified_at: float
    revision: int = 1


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

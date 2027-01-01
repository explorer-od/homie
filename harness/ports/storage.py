"""Storage port and in-memory fake (PRT-1, PRT-2)."""

import unicodedata
from typing import Protocol

from harness.ports.errors import (
    HomeErasedError,
    PortError,
    PortTimeoutError,
    ReceiptConflictError,
    StorageCorruptError,
    StorageError,
    StorageFullError,
)
from harness.ports.storage_types import (
    AppendRequest,
    AuditEvent,
    ClearRequest,
    DeleteRequest,
    EditRequest,
    PutIfRequest,
    StoredEntry,
    UndoOutcome,
    UndoRequest,
    WriteOutcome,
)


def normalize_fold(text: str) -> str:
    """NFC-normalize and casefold text for language-safe deduplication."""
    return unicodedata.normalize("NFC", text).casefold()


def audit_detail(detail: str, result: str) -> str:
    """The one log line detail every store writes for a request's outcome."""
    return f"{detail} result={result}"


def same_request(collection: str, first_value: str, request: AppendRequest) -> bool:
    """Whether a repeated receipt asks for what it first asked for.

    A store keeps the words first sent with each receipt and compares a repeat with those,
    never with the entry's words now, which a later edit may have changed.
    """
    same_words = normalize_fold(first_value) == normalize_fold(request.value)
    return collection == request.collection and same_words


def same_words(entry: StoredEntry, request: AppendRequest) -> bool:
    """Whether an entry on the list now says what a new request says (for dedupe)."""
    same_col = entry.collection == request.collection
    return same_col and normalize_fold(entry.value) == normalize_fold(request.value)


class StorePort(Protocol):
    """Per-home isolated storage interface.

    Every request that carries an audit event writes exactly one log line, in the same
    write as its outcome: the given detail followed by ``audit_detail``'s result. A receipt
    repeated with other words or another collection than it first carried raises
    ``ReceiptConflictError``; a later edit of the entry does not change what a repeat is
    compared with. An undo keeps the receipt and the words first sent with it: the same
    request delivered again after its undo adds nothing and answers ``added=False`` with an
    empty ``entry_id`` (its log line says ``undone``), other words under that receipt still
    raise ``ReceiptConflictError``, and only a request with a fresh receipt adds the words
    again. After ``erase_home`` adding, editing, settings and log writes to that home
    raise ``HomeErasedError``, undo answers ``missing``, deleting a setting answers ``False``,
    and nothing of the home can be read back. ``put_kv_if`` looks and writes in one step, so
    of two writers that read the same value only the first writes; no value is not an empty one.
    """

    ERRORS: tuple[type[PortError], ...] = (
        StorageError,
        StorageFullError,
        StorageCorruptError,
        ReceiptConflictError,
        HomeErasedError,
        PortTimeoutError,
    )

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        """Add one entry in one write with its log line, or report the entry already there."""
        ...

    def list_entries(
        self, home_id: str, collection: str, *, deadline_s: float
    ) -> list[StoredEntry]:
        """Return one collection of one home, oldest first; nothing of other homes."""
        ...

    def edit_entry(self, home_id: str, request: EditRequest, *, deadline_s: float) -> bool:
        """Change one entry of this home and raise its revision; False if it is not there."""
        ...

    def delete_entry(self, home_id: str, request: DeleteRequest, *, deadline_s: float) -> bool:
        """Remove one entry of this home; False if it is not there or revision changed."""
        ...

    def clear_collection(self, home_id: str, request: ClearRequest, *, deadline_s: float) -> int:
        """Remove all entries in one collection atomically; return how many were removed."""
        ...

    def undo_entry(
        self,
        home_id: str,
        receipt_id: str,
        *,
        now_s: float,
        max_age_s: float,
        deadline_s: float,
    ) -> UndoOutcome:
        """Undo by receipt within max_age_s, as undo_request with no collection."""
        ...

    def undo_request(self, home_id: str, request: UndoRequest, *, deadline_s: float) -> UndoOutcome:
        """Remove the entry a receipt made, unless it changed, expired or is elsewhere."""
        ...

    def put_kv(
        self, home_id: str, namespace: str, key: str, value: str, *, deadline_s: float
    ) -> None:
        """Save one setting of this home, replacing any value under the same key."""
        ...

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        """Save one setting only if it still holds ``expected``, in one step; True if it wrote."""
        ...

    def get_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> str | None:
        """Return one setting of this home, or None."""
        ...

    def delete_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> bool:
        """Delete one setting of this home; False if it was not there."""
        ...

    def log_event(
        self, home_id: str, event_type: str, detail: str, *, now_s: float, deadline_s: float
    ) -> None:
        """Write one log line for this home."""
        ...

    def read_events(self, home_id: str, *, deadline_s: float) -> list[AuditEvent]:
        """Return this home's log lines, oldest first."""
        ...

    def erase_home(self, home_id: str, *, deadline_s: float) -> bool:
        """Erase everything of one home for good; True if there was anything."""
        ...

    def is_home_erased(self, home_id: str, *, deadline_s: float) -> bool:
        """Tell whether this home has been erased."""
        ...


class FakeStore:
    """In-memory per-home isolated fake storage."""

    ERRORS: tuple[type[PortError], ...] = StorePort.ERRORS

    def __init__(self) -> None:
        self.fail_full = False
        self.fail_timeout = False
        self._entries: dict[str, list[StoredEntry]] = {}
        self._kv: dict[str, dict[tuple[str, str], str]] = {}
        self._events: dict[str, list[AuditEvent]] = {}
        self._erased: set[str] = set()
        self._first: dict[str, dict[str, tuple[str, str]]] = {}
        self._seq = 0

    def _guard(self, deadline_s: float, *, writing: bool = False) -> None:
        if deadline_s <= 0 or self.fail_timeout:
            raise PortTimeoutError("storage deadline exceeded")
        if writing and self.fail_full:
            raise StorageFullError("storage is full")

    def _live(self, home_id: str) -> None:
        if home_id in self._erased:
            raise HomeErasedError("home has been erased")

    def _audit(
        self, home_id: str, event: tuple[str, str] | None, result: str, now_s: float
    ) -> None:
        if event is not None:
            self._record_event(home_id, event[0], audit_detail(event[1], result), now_s)

    def _record_event(self, home_id: str, event_type: str, detail: str, now_s: float) -> None:
        self._seq += 1
        event = AuditEvent(
            event_id=f"ev-{self._seq}", event_type=event_type, detail=detail, created_at=now_s
        )
        self._events.setdefault(home_id, []).append(event)

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        """Add one entry in one write with its log line, or report the entry already there."""
        self._guard(deadline_s, writing=True)
        self._live(home_id)
        bucket = self._entries.setdefault(home_id, [])
        firsts = self._first.setdefault(home_id, {})
        first = firsts.get(request.receipt_id)
        if first is not None:
            if not same_request(first[0], first[1], request):
                raise ReceiptConflictError("receipt already used for another entry")
            if all(entry.receipt_id != request.receipt_id for entry in bucket):
                self._audit(home_id, request.audit_event, "undone", request.now_s)
                return WriteOutcome(added=False, entry_id="", receipt_id=request.receipt_id)
        for existing in bucket:
            repeat = existing.receipt_id == request.receipt_id
            if repeat or (request.dedupe and same_words(existing, request)):
                self._audit(home_id, request.audit_event, "existing", request.now_s)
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
            revision=1,
        )
        bucket.append(entry)
        firsts[request.receipt_id] = (request.collection, request.value)
        self._audit(home_id, request.audit_event, "added", request.now_s)
        return WriteOutcome(added=True, entry_id=entry_id, receipt_id=request.receipt_id)

    def list_entries(
        self, home_id: str, collection: str, *, deadline_s: float
    ) -> list[StoredEntry]:
        """Return one collection of one home, oldest first; nothing of other homes."""
        self._guard(deadline_s)
        return [e for e in self._entries.get(home_id, []) if e.collection == collection]

    def edit_entry(self, home_id: str, request: EditRequest, *, deadline_s: float) -> bool:
        """Change one entry of this home and raise its revision; False if absent or stale."""
        self._guard(deadline_s, writing=True)
        self._live(home_id)
        bucket = self._entries.get(home_id, [])
        for idx, entry in enumerate(bucket):
            same_id = entry.collection == request.collection and entry.entry_id == request.entry_id
            same_rev = (
                request.expected_revision is None or entry.revision == request.expected_revision
            )
            if same_id and same_rev:
                bucket[idx] = StoredEntry(
                    entry_id=entry.entry_id,
                    collection=entry.collection,
                    value=request.new_value,
                    receipt_id=entry.receipt_id,
                    created_at=entry.created_at,
                    modified_at=request.now_s,
                    revision=entry.revision + 1,
                )
                self._audit(home_id, request.audit_event, "updated", request.now_s)
                return True
        self._audit(home_id, request.audit_event, "missing", request.now_s)
        return False

    def delete_entry(self, home_id: str, request: DeleteRequest, *, deadline_s: float) -> bool:
        """Remove one entry of this home; False if absent or its revision changed."""
        self._guard(deadline_s, writing=True)
        self._live(home_id)
        bucket = self._entries.get(home_id, [])
        for idx, entry in enumerate(bucket):
            same_id = entry.collection == request.collection and entry.entry_id == request.entry_id
            same_rev = (
                request.expected_revision is None or entry.revision == request.expected_revision
            )
            if same_id and same_rev:
                del bucket[idx]
                self._audit(home_id, request.audit_event, "removed", request.now_s)
                return True
        self._audit(home_id, request.audit_event, "missing", request.now_s)
        return False

    def clear_collection(self, home_id: str, request: ClearRequest, *, deadline_s: float) -> int:
        """Remove all entries in one collection in one step; return how many were removed."""
        self._guard(deadline_s, writing=True)
        self._live(home_id)
        bucket = self._entries.get(home_id, [])
        kept = [e for e in bucket if e.collection != request.collection]
        removed = len(bucket) - len(kept)
        if removed:
            self._entries[home_id] = kept
        res = "removed" if removed else "missing"
        self._audit(home_id, request.audit_event, res, request.now_s)
        return removed

    def undo_entry(
        self,
        home_id: str,
        receipt_id: str,
        *,
        now_s: float,
        max_age_s: float,
        deadline_s: float,
    ) -> UndoOutcome:
        """Undo by receipt within max_age_s, as undo_request with no collection."""
        return self.undo_request(
            home_id,
            UndoRequest(receipt_id=receipt_id, now_s=now_s, max_age_s=max_age_s),
            deadline_s=deadline_s,
        )

    def undo_request(self, home_id: str, request: UndoRequest, *, deadline_s: float) -> UndoOutcome:
        """Remove the entry a receipt made, unless it changed, expired or is elsewhere."""
        self._guard(deadline_s, writing=True)
        bucket = self._entries.get(home_id, [])
        outcome = UndoOutcome(undone=False, reason="missing")
        for idx, entry in enumerate(bucket):
            if entry.receipt_id != request.receipt_id:
                continue
            if request.collection and entry.collection != request.collection:
                outcome = UndoOutcome(undone=False, reason="wrong_collection")
                break
            if request.now_s - entry.created_at > request.max_age_s:
                outcome = UndoOutcome(undone=False, reason="expired")
                break
            if entry.revision != 1:
                outcome = UndoOutcome(undone=False, reason="changed")
                break
            bucket.pop(idx)
            outcome = UndoOutcome(undone=True, reason="removed")
            break
        if home_id not in self._erased:
            self._audit(home_id, request.audit_event, outcome.reason, request.now_s)
        return outcome

    def put_kv(
        self, home_id: str, namespace: str, key: str, value: str, *, deadline_s: float
    ) -> None:
        """Save one setting of this home, replacing any value under the same key."""
        self._guard(deadline_s, writing=True)
        self._live(home_id)
        self._kv.setdefault(home_id, {})[namespace, key] = value

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        """Save one setting only if it still holds ``expected``, in one step; True if it wrote."""
        self._guard(deadline_s, writing=True)
        self._live(home_id)
        settings = self._kv.setdefault(home_id, {})
        if settings.get((request.namespace, request.key)) != request.expected:
            return False
        settings[request.namespace, request.key] = request.value
        return True

    def get_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> str | None:
        """Return one setting of this home, or None."""
        self._guard(deadline_s)
        return self._kv.get(home_id, {}).get((namespace, key))

    def delete_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> bool:
        """Delete one setting of this home; False if it was not there."""
        self._guard(deadline_s, writing=True)
        return self._kv.get(home_id, {}).pop((namespace, key), None) is not None

    def log_event(
        self, home_id: str, event_type: str, detail: str, *, now_s: float, deadline_s: float
    ) -> None:
        """Write one log line for this home."""
        self._guard(deadline_s, writing=True)
        self._live(home_id)
        self._record_event(home_id, event_type, detail, now_s)

    def read_events(self, home_id: str, *, deadline_s: float) -> list[AuditEvent]:
        """Return this home's log lines, oldest first."""
        self._guard(deadline_s)
        return list(self._events.get(home_id, []))

    def erase_home(self, home_id: str, *, deadline_s: float) -> bool:
        """Erase everything of one home for good; True if there was anything."""
        self._guard(deadline_s, writing=True)
        existed = home_id in self._entries or home_id in self._kv or home_id in self._events
        self._entries.pop(home_id, None)
        self._first.pop(home_id, None)
        self._kv.pop(home_id, None)
        self._events.pop(home_id, None)
        self._erased.add(home_id)
        return existed

    def is_home_erased(self, home_id: str, *, deadline_s: float) -> bool:
        """Tell whether this home has been erased."""
        self._guard(deadline_s)
        return home_id in self._erased

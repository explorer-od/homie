"""Records service owning per-home isolation, undo, erase, and safe logs (REC-1..6)."""

from harness.ports.clock import ClockPort
from harness.ports.errors import StorageError
from harness.ports.storage import (
    AppendRequest,
    AuditEvent,
    EditRequest,
    PutIfRequest,
    StoredEntry,
    StorePort,
    UndoOutcome,
    UndoRequest,
    WriteOutcome,
)


class RecordsService:
    """Generic per-home record operations over StorePort."""

    def __init__(
        self,
        store: StorePort,
        clock: ClockPort,
        *,
        deadline_s: float = 2.0,
        undo_window_s: float = 600.0,
    ) -> None:
        self._store = store
        self._clock = clock
        self._deadline_s = deadline_s
        self._undo_window_s = undo_window_s

    def _check_active(self, home_id: str) -> None:
        if self._store.is_home_erased(home_id, deadline_s=self._deadline_s):
            raise StorageError("home has been erased")

    def add(
        self,
        home_id: str,
        collection: str,
        value: str,
        *,
        dedupe: bool,
        receipt_id: str,
    ) -> WriteOutcome:
        """Put one thing on a list of this home, or say that it is there already."""
        self._check_active(home_id)
        now = self._clock.now(deadline_s=self._deadline_s)
        req = AppendRequest(
            collection=collection,
            value=value,
            dedupe=dedupe,
            receipt_id=receipt_id,
            now_s=now,
            audit_event=("collection.add", f"collection={collection}"),
        )
        return self._store.append_entry(home_id, req, deadline_s=self._deadline_s)

    def read(self, home_id: str, collection: str) -> list[StoredEntry]:
        """Return one collection of a live home, oldest first."""
        self._check_active(home_id)
        return self._store.list_entries(home_id, collection, deadline_s=self._deadline_s)

    def edit(self, home_id: str, collection: str, entry_id: str, new_value: str) -> bool:
        """Change one entry of a live home with its log line; False if it is not there."""
        self._check_active(home_id)
        now = self._clock.now(deadline_s=self._deadline_s)
        req = EditRequest(
            collection=collection,
            entry_id=entry_id,
            new_value=new_value,
            now_s=now,
            audit_event=("collection.edit", f"collection={collection}"),
        )
        return self._store.edit_entry(home_id, req, deadline_s=self._deadline_s)

    def undo(self, home_id: str, receipt_id: str, *, collection: str = "") -> UndoOutcome:
        """Undo what a receipt added within the undo window, with its log line."""
        self._check_active(home_id)
        now = self._clock.now(deadline_s=self._deadline_s)
        req = UndoRequest(
            receipt_id=receipt_id,
            now_s=now,
            max_age_s=self._undo_window_s,
            collection=collection,
            audit_event=("collection.undo", f"collection={collection or '*'}"),
        )
        return self._store.undo_request(home_id, req, deadline_s=self._deadline_s)

    def put_kv(self, home_id: str, namespace: str, key: str, value: str) -> None:
        """Keep one note for this home, under its own name."""
        self._check_active(home_id)
        self._store.put_kv(home_id, namespace, key, value, deadline_s=self._deadline_s)

    def put_kv_if(
        self, home_id: str, namespace: str, key: str, expected: str | None, value: str
    ) -> bool:
        """Save one setting of a live home only over the value expected; True if it wrote."""
        self._check_active(home_id)
        request = PutIfRequest(namespace, key, expected=expected, value=value)
        return self._store.put_kv_if(home_id, request, deadline_s=self._deadline_s)

    def get_kv(self, home_id: str, namespace: str, key: str) -> str | None:
        """Return one setting of a live home, or None."""
        self._check_active(home_id)
        return self._store.get_kv(home_id, namespace, key, deadline_s=self._deadline_s)

    def delete_kv(self, home_id: str, namespace: str, key: str) -> bool:
        """Delete one setting of a live home; False if it was not there."""
        self._check_active(home_id)
        return self._store.delete_kv(home_id, namespace, key, deadline_s=self._deadline_s)

    def audit_events(self, home_id: str) -> list[AuditEvent]:
        """Return a live home's log lines, oldest first."""
        self._check_active(home_id)
        return self._store.read_events(home_id, deadline_s=self._deadline_s)

    def erase_home(self, home_id: str) -> None:
        """Erase everything of one home for good."""
        self._store.erase_home(home_id, deadline_s=self._deadline_s)

    def is_erased(self, home_id: str) -> bool:
        """Tell whether this home has been erased."""
        return self._store.is_home_erased(home_id, deadline_s=self._deadline_s)

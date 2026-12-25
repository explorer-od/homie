"""Records service owning per-home isolation, undo, erase, and safe logs (REC-1..6)."""

from harness.ports.clock import ClockPort
from harness.ports.errors import StorageError
from harness.ports.storage import (
    AppendRequest,
    AuditEvent,
    EditRequest,
    StoredEntry,
    StorePort,
    UndoOutcome,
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
        self._erased: set[str] = set()

    def _check_active(self, home_id: str) -> None:
        if home_id in self._erased:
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
        self._check_active(home_id)
        now = self._clock.now(deadline_s=self._deadline_s)
        req = AppendRequest(
            collection=collection,
            value=value,
            dedupe=dedupe,
            receipt_id=receipt_id,
            now_s=now,
        )
        outcome = self._store.append_entry(home_id, req, deadline_s=self._deadline_s)
        self._store.log_event(
            home_id,
            "collection.add",
            f"collection={collection} added={outcome.added}",
            now_s=now,
            deadline_s=self._deadline_s,
        )
        return outcome

    def read(self, home_id: str, collection: str) -> list[StoredEntry]:
        self._check_active(home_id)
        return self._store.list_entries(home_id, collection, deadline_s=self._deadline_s)

    def edit(self, home_id: str, collection: str, entry_id: str, new_value: str) -> bool:
        self._check_active(home_id)
        now = self._clock.now(deadline_s=self._deadline_s)
        req = EditRequest(collection=collection, entry_id=entry_id, new_value=new_value, now_s=now)
        updated = self._store.edit_entry(home_id, req, deadline_s=self._deadline_s)
        self._store.log_event(
            home_id,
            "collection.edit",
            f"collection={collection} updated={updated}",
            now_s=now,
            deadline_s=self._deadline_s,
        )
        return updated

    def undo(self, home_id: str, receipt_id: str) -> UndoOutcome:
        self._check_active(home_id)
        now = self._clock.now(deadline_s=self._deadline_s)
        outcome = self._store.undo_entry(
            home_id,
            receipt_id,
            now_s=now,
            max_age_s=self._undo_window_s,
            deadline_s=self._deadline_s,
        )
        self._store.log_event(
            home_id,
            "collection.undo",
            f"reason={outcome.reason}",
            now_s=now,
            deadline_s=self._deadline_s,
        )
        return outcome

    def put_kv(self, home_id: str, namespace: str, key: str, value: str) -> None:
        self._check_active(home_id)
        self._store.put_kv(home_id, namespace, key, value, deadline_s=self._deadline_s)

    def get_kv(self, home_id: str, namespace: str, key: str) -> str | None:
        self._check_active(home_id)
        return self._store.get_kv(home_id, namespace, key, deadline_s=self._deadline_s)

    def delete_kv(self, home_id: str, namespace: str, key: str) -> bool:
        self._check_active(home_id)
        return self._store.delete_kv(home_id, namespace, key, deadline_s=self._deadline_s)

    def audit_events(self, home_id: str) -> list[AuditEvent]:
        self._check_active(home_id)
        return self._store.read_events(home_id, deadline_s=self._deadline_s)

    def erase_home(self, home_id: str) -> None:
        self._erased.add(home_id)

    def is_erased(self, home_id: str) -> bool:
        return home_id in self._erased

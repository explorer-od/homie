"""Records service owning per-home isolation, undo, erase, and safe logs (REC-1..6)."""

from harness.ports.clock import ClockPort
from harness.ports.errors import StorageError
from harness.ports.storage import (
    AppendRequest,
    AuditEvent,
    ClearRequest,
    DeleteRequest,
    EditRequest,
    PutIfRequest,
    StoredEntry,
    StorePort,
    UndoOutcome,
    UndoRequest,
    WriteOutcome,
    normalize_fold,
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
        """Add one entry to a live home with its log line, or report the entry already there."""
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

    def remove_entry(
        self, home_id: str, collection: str, entry_id: str, *, expected_revision: int
    ) -> bool:
        """Remove one specific entry only if its revision still matches."""
        self._check_active(home_id)
        now = self._clock.now(deadline_s=self._deadline_s)
        req = DeleteRequest(
            collection=collection,
            entry_id=entry_id,
            now_s=now,
            audit_event=("collection.remove", f"collection={collection}"),
            expected_revision=expected_revision,
        )
        return self._store.delete_entry(home_id, req, deadline_s=self._deadline_s)

    def edit_entry_if(
        self,
        home_id: str,
        collection: str,
        entry_id: str,
        new_value: str,
        *,
        expected_revision: int,
    ) -> bool:
        """Edit one specific entry only if its revision still matches."""
        self._check_active(home_id)
        now = self._clock.now(deadline_s=self._deadline_s)
        req = EditRequest(
            collection=collection,
            entry_id=entry_id,
            new_value=new_value,
            now_s=now,
            audit_event=("collection.edit", f"collection={collection}"),
            expected_revision=expected_revision,
        )
        return self._store.edit_entry(home_id, req, deadline_s=self._deadline_s)

    def find_target(self, home_id: str, collection: str, action: str, value: str) -> str:
        """Return ``entry_id@revision`` for the first entry matching a remove/update, or ''."""
        self._check_active(home_id)
        lookup = value
        if action == "collection.update":
            if value.count(" => ") + value.count(" -> ") != 1:
                return ""
            sep = " => " if " => " in value else " -> "
            lookup, new_val = (p.strip() for p in value.split(sep, 1))
            if not (lookup and new_val):
                return ""
        elif action != "collection.remove":
            return ""
        target = normalize_fold(lookup)
        for entry in self._store.list_entries(home_id, collection, deadline_s=self._deadline_s):
            if normalize_fold(entry.value) == target:
                return f"{entry.entry_id}@{entry.revision}"
        return ""

    def remove(self, home_id: str, collection: str, value: str) -> bool:
        """Remove the first entry matching ``value`` (case/space folded); False if absent."""
        self._check_active(home_id)
        target = normalize_fold(value)
        for entry in self._store.list_entries(home_id, collection, deadline_s=self._deadline_s):
            if normalize_fold(entry.value) == target:
                now = self._clock.now(deadline_s=self._deadline_s)
                req = DeleteRequest(
                    collection=collection,
                    entry_id=entry.entry_id,
                    now_s=now,
                    audit_event=("collection.remove", f"collection={collection}"),
                    expected_revision=entry.revision,
                )
                return self._store.delete_entry(home_id, req, deadline_s=self._deadline_s)
        return False

    def update(self, home_id: str, collection: str, old_value: str, new_value: str) -> bool:
        """Update the first entry matching ``old_value`` to ``new_value``; False if absent."""
        self._check_active(home_id)
        target = normalize_fold(old_value)
        for entry in self._store.list_entries(home_id, collection, deadline_s=self._deadline_s):
            if normalize_fold(entry.value) == target:
                now = self._clock.now(deadline_s=self._deadline_s)
                req = EditRequest(
                    collection=collection,
                    entry_id=entry.entry_id,
                    new_value=new_value,
                    now_s=now,
                    audit_event=("collection.edit", f"collection={collection}"),
                    expected_revision=entry.revision,
                )
                return self._store.edit_entry(home_id, req, deadline_s=self._deadline_s)
        return False

    def clear(self, home_id: str, collection: str) -> int:
        """Remove all entries in one collection atomically and return how many were removed."""
        self._check_active(home_id)
        now = self._clock.now(deadline_s=self._deadline_s)
        req = ClearRequest(
            collection=collection,
            now_s=now,
            audit_event=("collection.clear", f"collection={collection}"),
        )
        return self._store.clear_collection(home_id, req, deadline_s=self._deadline_s)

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
        """Save one setting of a live home."""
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

"""Records service owning per-home isolation, undo, erase, and safe logs (stub)."""

from harness.ports.clock import ClockPort
from harness.ports.storage import (
    AuditEvent,
    StoredEntry,
    StorePort,
    UndoOutcome,
    WriteOutcome,
)


class RecordsService:
    """Generic per-home record operations over StorePort (stub)."""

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

    def add(
        self,
        home_id: str,
        collection: str,
        value: str,
        *,
        dedupe: bool,
        receipt_id: str,
    ) -> WriteOutcome:
        raise NotImplementedError

    def read(self, home_id: str, collection: str) -> list[StoredEntry]:
        raise NotImplementedError

    def edit(self, home_id: str, collection: str, entry_id: str, new_value: str) -> bool:
        raise NotImplementedError

    def undo(self, home_id: str, receipt_id: str) -> UndoOutcome:
        raise NotImplementedError

    def put_kv(self, home_id: str, namespace: str, key: str, value: str) -> None:
        raise NotImplementedError

    def get_kv(self, home_id: str, namespace: str, key: str) -> str | None:
        raise NotImplementedError

    def delete_kv(self, home_id: str, namespace: str, key: str) -> bool:
        raise NotImplementedError

    def audit_events(self, home_id: str) -> list[AuditEvent]:
        raise NotImplementedError

    def erase_home(self, home_id: str) -> None:
        raise NotImplementedError

    def is_erased(self, home_id: str) -> bool:
        raise NotImplementedError

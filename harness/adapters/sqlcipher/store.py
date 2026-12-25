"""SQLCipher per-home encrypted storage adapter (stub for red commit)."""

from pathlib import Path

from harness.ports.errors import PortError
from harness.ports.storage import (
    AppendRequest,
    AuditEvent,
    EditRequest,
    StoredEntry,
    StorePort,
    UndoOutcome,
    WriteOutcome,
)


class SqlCipherStore:
    """One SQLCipher-encrypted SQLite WAL file per home (stub)."""

    ERRORS: tuple[type[PortError], ...] = StorePort.ERRORS

    def __init__(self, data_dir: Path, master_key: str) -> None:
        self._data_dir = data_dir
        self._master_key = master_key

    def db_path(self, home_id: str) -> Path:
        raise NotImplementedError

    def erase_home(self, home_id: str) -> bool:
        raise NotImplementedError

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

    def delete_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> bool:
        raise NotImplementedError

    def log_event(
        self, home_id: str, event_type: str, detail: str, *, now_s: float, deadline_s: float
    ) -> None:
        raise NotImplementedError

    def read_events(self, home_id: str, *, deadline_s: float) -> list[AuditEvent]:
        raise NotImplementedError

"""SQLCipher per-home encrypted storage adapter (ADP-1, ADP-2, ADP-3, REC-6)."""

import hashlib
import hmac
import uuid
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import sqlite3 as sqlcipher3
else:
    import sqlcipher3

from harness.ports.errors import (
    PortError,
    PortTimeoutError,
    StorageCorruptError,
)
from harness.ports.storage import (
    AppendRequest,
    AuditEvent,
    EditRequest,
    StoredEntry,
    StorePort,
    UndoOutcome,
    WriteOutcome,
)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS entries (
    entry_id TEXT PRIMARY KEY,
    collection TEXT NOT NULL,
    value TEXT NOT NULL,
    value_fold TEXT NOT NULL,
    receipt_id TEXT NOT NULL UNIQUE,
    created_at REAL NOT NULL,
    modified_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS kv (
    namespace TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT NOT NULL,
    PRIMARY KEY (namespace, key)
);
CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,
    detail TEXT NOT NULL,
    created_at REAL NOT NULL
);
"""


class SqlCipherStore:
    """One SQLCipher-encrypted SQLite WAL file per home."""

    ERRORS: tuple[type[PortError], ...] = StorePort.ERRORS

    def __init__(self, data_dir: Path, master_key: str) -> None:
        self._data_dir = data_dir
        self._master_key = master_key
        self._data_dir.mkdir(parents=True, exist_ok=True)

    def db_path(self, home_id: str) -> Path:
        slug = hashlib.sha256(home_id.encode("utf-8")).hexdigest()[:24]
        return self._data_dir / f"{slug}.db"

    def _home_key_hex(self, home_id: str) -> str:
        return hmac.new(
            self._master_key.encode("utf-8"),
            home_id.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    @contextmanager
    def _open(self, home_id: str, deadline_s: float) -> Generator[sqlcipher3.Connection]:
        if deadline_s <= 0:
            raise PortTimeoutError("storage deadline exceeded")
        conn = sqlcipher3.connect(str(self.db_path(home_id)), timeout=deadline_s)
        try:
            key_hex = self._home_key_hex(home_id)
            conn.execute(f"PRAGMA key = \"x'{key_hex}'\"")
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(SCHEMA_SQL)
            yield conn
            conn.commit()
        except sqlcipher3.DatabaseError:
            raise StorageCorruptError("storage file unreadable") from None
        finally:
            conn.close()

    def erase_home(self, home_id: str) -> bool:
        path = self.db_path(home_id)
        existed = False
        for suffix in ("", "-wal", "-shm"):
            target = Path(f"{path}{suffix}")
            if target.exists():
                target.unlink()
                existed = True
        return existed

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        with self._open(home_id, deadline_s) as conn:
            row = conn.execute(
                "SELECT entry_id, receipt_id FROM entries WHERE receipt_id = ?",
                (request.receipt_id,),
            ).fetchone()
            if row is not None:
                return WriteOutcome(added=False, entry_id=str(row[0]), receipt_id=str(row[1]))
            folded = request.value.casefold()
            if request.dedupe:
                dup = conn.execute(
                    "SELECT entry_id, receipt_id FROM entries "
                    "WHERE collection = ? AND value_fold = ?",
                    (request.collection, folded),
                ).fetchone()
                if dup is not None:
                    return WriteOutcome(added=False, entry_id=str(dup[0]), receipt_id=str(dup[1]))
            entry_id = f"e-{uuid.uuid4().hex[:12]}"
            conn.execute(
                "INSERT INTO entries "
                "(entry_id, collection, value, value_fold, receipt_id, created_at, modified_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    entry_id,
                    request.collection,
                    request.value,
                    folded,
                    request.receipt_id,
                    request.now_s,
                    request.now_s,
                ),
            )
            return WriteOutcome(added=True, entry_id=entry_id, receipt_id=request.receipt_id)

    def list_entries(
        self, home_id: str, collection: str, *, deadline_s: float
    ) -> list[StoredEntry]:
        with self._open(home_id, deadline_s) as conn:
            rows = conn.execute(
                "SELECT entry_id, collection, value, receipt_id, created_at, modified_at "
                "FROM entries WHERE collection = ? ORDER BY rowid ASC",
                (collection,),
            ).fetchall()
            return [
                StoredEntry(
                    entry_id=str(r[0]),
                    collection=str(r[1]),
                    value=str(r[2]),
                    receipt_id=str(r[3]),
                    created_at=float(r[4]),
                    modified_at=float(r[5]),
                )
                for r in rows
            ]

    def edit_entry(self, home_id: str, request: EditRequest, *, deadline_s: float) -> bool:
        with self._open(home_id, deadline_s) as conn:
            cur = conn.execute(
                "UPDATE entries SET value = ?, value_fold = ?, modified_at = ? "
                "WHERE collection = ? AND entry_id = ?",
                (
                    request.new_value,
                    request.new_value.casefold(),
                    request.now_s,
                    request.collection,
                    request.entry_id,
                ),
            )
            return int(cur.rowcount) > 0

    def undo_entry(
        self,
        home_id: str,
        receipt_id: str,
        *,
        now_s: float,
        max_age_s: float,
        deadline_s: float,
    ) -> UndoOutcome:
        with self._open(home_id, deadline_s) as conn:
            row = conn.execute(
                "SELECT entry_id, created_at, modified_at FROM entries WHERE receipt_id = ?",
                (receipt_id,),
            ).fetchone()
            if row is None:
                return UndoOutcome(undone=False, reason="missing")
            created_at, modified_at = float(row[1]), float(row[2])
            if now_s - created_at > max_age_s:
                return UndoOutcome(undone=False, reason="expired")
            if modified_at != created_at:
                return UndoOutcome(undone=False, reason="changed")
            conn.execute("DELETE FROM entries WHERE receipt_id = ?", (receipt_id,))
            return UndoOutcome(undone=True, reason="removed")

    def put_kv(
        self, home_id: str, namespace: str, key: str, value: str, *, deadline_s: float
    ) -> None:
        with self._open(home_id, deadline_s) as conn:
            conn.execute(
                "INSERT INTO kv (namespace, key, value) VALUES (?, ?, ?) "
                "ON CONFLICT(namespace, key) DO UPDATE SET value = excluded.value",
                (namespace, key, value),
            )

    def get_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> str | None:
        with self._open(home_id, deadline_s) as conn:
            row = conn.execute(
                "SELECT value FROM kv WHERE namespace = ? AND key = ?",
                (namespace, key),
            ).fetchone()
            return None if row is None else str(row[0])

    def delete_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> bool:
        with self._open(home_id, deadline_s) as conn:
            cur = conn.execute(
                "DELETE FROM kv WHERE namespace = ? AND key = ?",
                (namespace, key),
            )
            return int(cur.rowcount) > 0

    def log_event(
        self, home_id: str, event_type: str, detail: str, *, now_s: float, deadline_s: float
    ) -> None:
        with self._open(home_id, deadline_s) as conn:
            event_id = f"ev-{uuid.uuid4().hex[:12]}"
            conn.execute(
                "INSERT INTO events (event_id, event_type, detail, created_at) VALUES (?, ?, ?, ?)",
                (event_id, event_type, detail, now_s),
            )

    def read_events(self, home_id: str, *, deadline_s: float) -> list[AuditEvent]:
        with self._open(home_id, deadline_s) as conn:
            rows = conn.execute(
                "SELECT event_id, event_type, detail, created_at FROM events ORDER BY rowid ASC"
            ).fetchall()
            return [
                AuditEvent(
                    event_id=str(r[0]),
                    event_type=str(r[1]),
                    detail=str(r[2]),
                    created_at=float(r[3]),
                )
                for r in rows
            ]

"""SQLCipher per-home encrypted storage adapter (ADP-1, ADP-2, ADP-3, REC-6)."""

import hashlib
import hmac
import os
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
    StorageFullError,
)
from harness.ports.storage import (
    AppendRequest,
    AuditEvent,
    EditRequest,
    StoredEntry,
    StorePort,
    UndoOutcome,
    UndoRequest,
    WriteOutcome,
    normalize_fold,
)

MIN_MASTER_KEY_LEN = 16
TOMBSTONE_KEY_SCOPE = "__homie_tombstones__"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS entries (
    entry_id TEXT PRIMARY KEY,
    collection TEXT NOT NULL,
    value TEXT NOT NULL,
    value_fold TEXT NOT NULL,
    receipt_id TEXT NOT NULL UNIQUE,
    created_at REAL NOT NULL,
    modified_at REAL NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1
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

TOMBSTONE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS tombstones (
    home_hash TEXT PRIMARY KEY
);
"""


def _check_deadline(deadline_s: float) -> None:
    if deadline_s <= 0:
        raise PortTimeoutError("storage deadline exceeded")


def _map_db_error(exc: Exception) -> PortError:
    msg = str(exc).lower()
    if "full" in msg:
        return StorageFullError("storage full")
    if "locked" in msg or "busy" in msg:
        return PortTimeoutError("storage busy")
    return StorageCorruptError("storage file unreadable")


def _insert_event(
    conn: sqlcipher3.Connection, audit_event: tuple[str, str] | None, now_s: float
) -> None:
    if audit_event is None:
        return
    event_id = f"ev-{uuid.uuid4().hex[:12]}"
    conn.execute(
        "INSERT INTO events (event_id, event_type, detail, created_at) VALUES (?, ?, ?, ?)",
        (event_id, audit_event[0], audit_event[1], now_s),
    )


class SqlCipherStore:
    """One SQLCipher-encrypted SQLite WAL file per home."""

    ERRORS: tuple[type[PortError], ...] = StorePort.ERRORS

    def __init__(self, data_dir: Path, master_key: str) -> None:
        if len(master_key.strip()) < MIN_MASTER_KEY_LEN:
            raise ValueError("master_key must be at least 16 characters")
        self._data_dir = data_dir
        self._master_key = master_key
        self._data_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(self._data_dir, 0o700)

    def db_path(self, home_id: str) -> Path:
        slug = hashlib.sha256(home_id.encode("utf-8")).hexdigest()[:24]
        return self._data_dir / f"{slug}.db"

    def _tombstone_path(self) -> Path:
        return self._data_dir / "_tombstones.db"

    def _home_key_hex(self, home_id: str) -> str:
        return hmac.new(
            self._master_key.encode("utf-8"),
            home_id.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    @contextmanager
    def _open_path(
        self, path: Path, key_hex: str, schema: str, deadline_s: float
    ) -> Generator[sqlcipher3.Connection]:
        _check_deadline(deadline_s)
        conn = sqlcipher3.connect(str(path), timeout=deadline_s)
        try:
            conn.execute(f"PRAGMA key = \"x'{key_hex}'\"")
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(schema)
            yield conn
            conn.commit()
            os.chmod(path, 0o600)
        except sqlcipher3.DatabaseError as exc:
            raise _map_db_error(exc) from None
        finally:
            conn.close()

    @contextmanager
    def _open(self, home_id: str, deadline_s: float) -> Generator[sqlcipher3.Connection]:
        with self._open_path(
            self.db_path(home_id), self._home_key_hex(home_id), SCHEMA_SQL, deadline_s
        ) as conn:
            yield conn

    def erase_home(self, home_id: str, *, deadline_s: float) -> bool:
        _check_deadline(deadline_s)
        path = self.db_path(home_id)
        existed = False
        for suffix in ("", "-wal", "-shm"):
            target = Path(f"{path}{suffix}")
            if target.exists():
                target.unlink()
                existed = True
        home_hash = hashlib.sha256(home_id.encode("utf-8")).hexdigest()
        with self._open_path(
            self._tombstone_path(),
            self._home_key_hex(TOMBSTONE_KEY_SCOPE),
            TOMBSTONE_SCHEMA_SQL,
            deadline_s,
        ) as conn:
            conn.execute(
                "INSERT OR IGNORE INTO tombstones (home_hash) VALUES (?)",
                (home_hash,),
            )
        return existed

    def is_home_erased(self, home_id: str, *, deadline_s: float) -> bool:
        _check_deadline(deadline_s)
        if not self._tombstone_path().exists():
            return False
        home_hash = hashlib.sha256(home_id.encode("utf-8")).hexdigest()
        with self._open_path(
            self._tombstone_path(),
            self._home_key_hex(TOMBSTONE_KEY_SCOPE),
            TOMBSTONE_SCHEMA_SQL,
            deadline_s,
        ) as conn:
            row = conn.execute(
                "SELECT 1 FROM tombstones WHERE home_hash = ?",
                (home_hash,),
            ).fetchone()
            return row is not None

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        with self._open(home_id, deadline_s) as conn:
            row = conn.execute(
                "SELECT entry_id, receipt_id FROM entries WHERE receipt_id = ?",
                (request.receipt_id,),
            ).fetchone()
            if row is not None:
                _insert_event(conn, request.audit_event, request.now_s)
                return WriteOutcome(added=False, entry_id=str(row[0]), receipt_id=str(row[1]))
            folded = normalize_fold(request.value)
            if request.dedupe:
                dup = conn.execute(
                    "SELECT entry_id, receipt_id FROM entries "
                    "WHERE collection = ? AND value_fold = ?",
                    (request.collection, folded),
                ).fetchone()
                if dup is not None:
                    _insert_event(conn, request.audit_event, request.now_s)
                    return WriteOutcome(added=False, entry_id=str(dup[0]), receipt_id=str(dup[1]))
            entry_id = f"e-{uuid.uuid4().hex[:12]}"
            conn.execute(
                "INSERT INTO entries "
                "(entry_id, collection, value, value_fold, receipt_id, "
                "created_at, modified_at, revision) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 1)",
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
            _insert_event(conn, request.audit_event, request.now_s)
            return WriteOutcome(added=True, entry_id=entry_id, receipt_id=request.receipt_id)

    def list_entries(
        self, home_id: str, collection: str, *, deadline_s: float
    ) -> list[StoredEntry]:
        _check_deadline(deadline_s)
        if not self.db_path(home_id).exists():
            return []
        with self._open(home_id, deadline_s) as conn:
            rows = conn.execute(
                "SELECT entry_id, collection, value, receipt_id, created_at, modified_at, revision "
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
                    revision=int(r[6]),
                )
                for r in rows
            ]

    def edit_entry(self, home_id: str, request: EditRequest, *, deadline_s: float) -> bool:
        _check_deadline(deadline_s)
        if not self.db_path(home_id).exists():
            return False
        with self._open(home_id, deadline_s) as conn:
            cur = conn.execute(
                "UPDATE entries "
                "SET value = ?, value_fold = ?, modified_at = ?, revision = revision + 1 "
                "WHERE collection = ? AND entry_id = ?",
                (
                    request.new_value,
                    normalize_fold(request.new_value),
                    request.now_s,
                    request.collection,
                    request.entry_id,
                ),
            )
            _insert_event(conn, request.audit_event, request.now_s)
            return int(cur.rowcount) > 0

    def undo_request(self, home_id: str, request: UndoRequest, *, deadline_s: float) -> UndoOutcome:
        _check_deadline(deadline_s)
        if not self.db_path(home_id).exists():
            return UndoOutcome(undone=False, reason="missing")
        with self._open(home_id, deadline_s) as conn:
            row = conn.execute(
                "SELECT entry_id, created_at, revision, collection "
                "FROM entries WHERE receipt_id = ?",
                (request.receipt_id,),
            ).fetchone()
            outcome = self._eval_undo(conn, row, request)
            _insert_event(conn, request.audit_event, request.now_s)
            return outcome

    def _eval_undo(
        self,
        conn: sqlcipher3.Connection,
        row: tuple[object, ...] | None,
        request: UndoRequest,
    ) -> UndoOutcome:
        if row is None:
            return UndoOutcome(undone=False, reason="missing")
        if request.collection and str(row[3]) != request.collection:
            return UndoOutcome(undone=False, reason="wrong_collection")
        if request.now_s - float(str(row[1])) > request.max_age_s:
            return UndoOutcome(undone=False, reason="expired")
        if int(str(row[2])) != 1:
            return UndoOutcome(undone=False, reason="changed")
        conn.execute("DELETE FROM entries WHERE receipt_id = ?", (request.receipt_id,))
        return UndoOutcome(undone=True, reason="removed")

    def undo_entry(
        self,
        home_id: str,
        receipt_id: str,
        *,
        now_s: float,
        max_age_s: float,
        deadline_s: float,
    ) -> UndoOutcome:
        return self.undo_request(
            home_id,
            UndoRequest(receipt_id=receipt_id, now_s=now_s, max_age_s=max_age_s),
            deadline_s=deadline_s,
        )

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
        _check_deadline(deadline_s)
        if not self.db_path(home_id).exists():
            return None
        with self._open(home_id, deadline_s) as conn:
            row = conn.execute(
                "SELECT value FROM kv WHERE namespace = ? AND key = ?",
                (namespace, key),
            ).fetchone()
            return None if row is None else str(row[0])

    def delete_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> bool:
        _check_deadline(deadline_s)
        if not self.db_path(home_id).exists():
            return False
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
            _insert_event(conn, (event_type, detail), now_s)

    def read_events(self, home_id: str, *, deadline_s: float) -> list[AuditEvent]:
        _check_deadline(deadline_s)
        if not self.db_path(home_id).exists():
            return []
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

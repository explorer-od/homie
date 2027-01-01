"""SQLCipher per-home encrypted storage adapter (ADP-1, ADP-2, ADP-3, REC-4, REC-6).

Every write runs in one ``BEGIN IMMEDIATE`` transaction, so looking and writing are one step
and requests at the same time are served one after another. A home file only ever appears
whole: it is made under a private name and linked into place. Erase writes the home's mark
first, then waits for the home's writer and deletes its files; the mark is checked before
connecting and again inside each write. The mark keeps a home erased across restarts and
when a single home file is put back from a backup. Restoring a backup of the whole data
folder brings the marks back with it, so that case belongs to the restore slice. A home file
or erase list of an earlier version is upgraded before it serves anything, or refused by
name (see ``schema``).
"""

import hashlib
import hmac
import os
import uuid
from collections.abc import Generator, Iterable
from contextlib import closing, contextmanager, suppress
from pathlib import Path
from typing import TYPE_CHECKING

# sqlcipher3 ships no type stubs; it mirrors the standard sqlite3 API, so the type check
# reads sqlite3's stubs in its place.
if TYPE_CHECKING:
    import sqlite3 as sqlcipher3
else:
    import sqlcipher3

from harness.adapters.sqlcipher.files import (
    MIN_MASTER_KEY_LEN,
    OPEN_S,
    check_deadline,
    delete_files,
    home_files,
    map_db_error,
    write_mark,
)
from harness.adapters.sqlcipher.opening import make_ready, open_with_or_without_room
from harness.adapters.sqlcipher.rows import (
    clear_rows,
    delete_row,
    edit_row,
    event_rows,
    insert_event,
    insert_raw_event,
    kv_row,
    put_kv_row,
    put_kv_row_if,
    undo_row,
)
from harness.adapters.sqlcipher.schema import (
    OLD_ERASE_LIST,
    OLD_ERASE_LIST_SCOPE,
    RECEIPT_SQL,
    SCHEMA_SQL,
    old_erased_slugs,
    upgrade,
)
from harness.ports.errors import (
    HomeErasedError,
    PortError,
    ReceiptConflictError,
    StorageCorruptError,
    StorageError,
)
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


class SqlCipherStore:
    """One SQLCipher-encrypted SQLite WAL file per home."""

    ERRORS: tuple[type[PortError], ...] = StorePort.ERRORS

    def __init__(self, data_dir: Path, master_key: str) -> None:
        if len(master_key.strip()) < MIN_MASTER_KEY_LEN:
            raise ValueError("master_key must be at least 16 characters")
        self._data_dir = data_dir
        self._master_key = master_key
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._data_dir.chmod(0o700)
        if (self._data_dir / OLD_ERASE_LIST).exists():
            self._carry_old_erase_list()

    def db_path(self, home_id: str) -> Path:
        """Return the path of a home's file, named by a hash and never by the home id."""
        return self._data_dir / f"{self._slug(home_id)}.db"

    def _slug(self, home_id: str) -> str:
        return hashlib.sha256(home_id.encode("utf-8")).hexdigest()[:24]

    def _mark_path(self, home_id: str) -> Path:
        return self._data_dir / f"{self._slug(home_id)}.erased"

    def _carry_old_erase_list(self) -> None:
        """Mark each home of the first version's erase list before serving anything."""
        old = self._data_dir / OLD_ERASE_LIST
        key_hex = self._home_key_hex(OLD_ERASE_LIST_SCOPE)
        try:
            with self._session(old, key_hex, OPEN_S, mode="rw") as conn:
                slugs = old_erased_slugs(conn)
        except PortError:
            raise StorageError("old erase list could not be read") from None
        for slug in slugs:
            write_mark(self._data_dir / f"{slug}.erased", self._data_dir)
            delete_files(self._data_dir / f"{slug}.db")
        delete_files(old)

    def _is_marked(self, home_id: str) -> bool:
        return self._mark_path(home_id).exists()

    def _home_key_hex(self, home_id: str) -> str:
        key, msg = self._master_key.encode("utf-8"), home_id.encode("utf-8")
        return hmac.new(key, msg, hashlib.sha256).hexdigest()

    @contextmanager
    def _session(
        self, path: Path, key_hex: str, deadline_s: float, *, mode: str = ""
    ) -> Generator[sqlcipher3.Connection]:
        """A keyed WAL connection that may create the file, or opens it rw or ro by mode."""
        check_deadline(deadline_s)

        def opened(locking: str) -> sqlcipher3.Connection:
            if not mode:
                conn = sqlcipher3.connect(str(path), timeout=deadline_s)
            else:
                target = f"{path.resolve().as_uri()}?mode={mode}"
                conn = sqlcipher3.connect(target, timeout=deadline_s, uri=True)
            try:
                make_ready(conn, key_hex, locking)
            except BaseException:
                conn.close()
                raise
            return conn

        try:
            with closing(open_with_or_without_room(opened, deadline_s)) as conn:
                yield conn
        except sqlcipher3.DatabaseError as exc:
            raise map_db_error(exc) from None

    def _create_if_missing(self, path: Path, key_hex: str, deadline_s: float) -> None:
        """Make a home file whole under a private name, then link it into place."""
        if path.exists():
            return
        draft = path.with_name(f".{path.name}.{uuid.uuid4().hex}")
        try:
            draft.touch(mode=0o600, exist_ok=False)
            with self._session(draft, key_hex, deadline_s) as conn:
                conn.executescript(SCHEMA_SQL)
            with suppress(FileExistsError):
                os.link(draft, path)
        finally:
            delete_files(draft)

    @contextmanager
    def _write(self, home_id: str, deadline_s: float) -> Generator[sqlcipher3.Connection]:
        """One serialized write transaction on a live home, or HomeErasedError."""
        check_deadline(deadline_s)
        if self._is_marked(home_id):
            raise HomeErasedError("home has been erased")
        path, key_hex = self.db_path(home_id), self._home_key_hex(home_id)
        try:
            try:
                self._create_if_missing(path, key_hex, deadline_s)
                path.chmod(0o600)
            except OSError:
                raise StorageError("storage file could not be prepared") from None
            with self._session(path, key_hex, deadline_s) as conn:
                upgrade(conn)
                conn.execute("BEGIN IMMEDIATE")
                if self._is_marked(home_id):
                    raise HomeErasedError("home has been erased")
                yield conn
                conn.execute("COMMIT")
        except PortError:
            if self._is_marked(home_id):
                delete_files(path)
                raise HomeErasedError("home has been erased") from None
            raise

    def _readable(self, home_id: str, deadline_s: float) -> bool:
        check_deadline(deadline_s)
        return not self._is_marked(home_id) and self.db_path(home_id).exists()

    @contextmanager
    def _read(self, home_id: str, deadline_s: float) -> Generator[sqlcipher3.Connection]:
        path, key = self.db_path(home_id), self._home_key_hex(home_id)
        with self._session(path, key, deadline_s, mode="rw") as conn:
            upgrade(conn)
            yield conn

    def check_key(self, home_ids: Iterable[str], *, deadline_s: float) -> bool:
        """Prove the main key opens these homes' files read-only, creating and changing nothing.

        A file that does not open raises StorageCorruptError. False means the folder holds home
        data but none of these homes has a file: a file is named by a hash, so opens by its id.
        """
        check_deadline(deadline_s)
        files = home_files(self._data_dir)
        named = [home_id for home_id in home_ids if self.db_path(home_id).name in files]
        for home_id in named:
            path, key_hex = self.db_path(home_id), self._home_key_hex(home_id)
            with self._session(path, key_hex, deadline_s, mode="ro&immutable=1"):
                pass
        return bool(named) or not files

    def erase_home(self, home_id: str, *, deadline_s: float) -> bool:
        """Erase everything of one home for good; True if there was anything."""
        check_deadline(deadline_s)
        write_mark(self._mark_path(home_id), self._data_dir)
        path = self.db_path(home_id)
        existed = path.exists()
        if existed:
            # Wait for a write already under way; a damaged file has no writer to wait for.
            with (
                suppress(StorageCorruptError),
                self._session(path, self._home_key_hex(home_id), deadline_s, mode="rw") as conn,
            ):
                conn.execute("BEGIN IMMEDIATE")
        delete_files(path)
        return existed

    def is_home_erased(self, home_id: str, *, deadline_s: float) -> bool:
        """Tell whether this home has been erased."""
        check_deadline(deadline_s)
        return self._is_marked(home_id)

    def append_entry(
        self, home_id: str, request: AppendRequest, *, deadline_s: float
    ) -> WriteOutcome:
        """Add one entry in one write with its log line, or report the entry already there."""
        folded = normalize_fold(request.value)
        with self._write(home_id, deadline_s) as conn:
            row = conn.execute(RECEIPT_SQL, (request.receipt_id,) * 2).fetchone()
            if row is not None:
                if (str(row[1]), str(row[2])) != (request.collection, folded):
                    raise ReceiptConflictError("receipt already used for another entry")
                result = "existing" if row[0] else "undone"
                insert_event(conn, request.audit_event, result, request.now_s)
                return WriteOutcome(
                    added=False, entry_id=str(row[0]), receipt_id=request.receipt_id
                )
            if request.dedupe:
                dup = conn.execute(
                    "SELECT entry_id, receipt_id FROM entries "
                    "WHERE collection = ? AND value_fold = ?",
                    (request.collection, folded),
                ).fetchone()
                if dup is not None:
                    insert_event(conn, request.audit_event, "existing", request.now_s)
                    return WriteOutcome(added=False, entry_id=str(dup[0]), receipt_id=str(dup[1]))
            entry_id = f"e-{uuid.uuid4().hex[:12]}"
            conn.execute(
                "INSERT INTO entries "
                "(entry_id, collection, value, value_fold, first_fold, receipt_id, "
                "created_at, modified_at, revision) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)",
                (
                    entry_id,
                    request.collection,
                    request.value,
                    folded,
                    folded,
                    request.receipt_id,
                    request.now_s,
                    request.now_s,
                ),
            )
            insert_event(conn, request.audit_event, "added", request.now_s)
            return WriteOutcome(added=True, entry_id=entry_id, receipt_id=request.receipt_id)

    def list_entries(
        self, home_id: str, collection: str, *, deadline_s: float
    ) -> list[StoredEntry]:
        """Return one collection of one home, oldest first; nothing of other homes."""
        if not self._readable(home_id, deadline_s):
            return []
        with self._read(home_id, deadline_s) as conn:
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
        """Change one entry of this home and raise its revision; False if it is not there."""
        if not self._readable(home_id, deadline_s):
            return False
        with self._write(home_id, deadline_s) as conn:
            edited = edit_row(conn, request)
            res = "updated" if edited else "missing"
            insert_event(conn, request.audit_event, res, request.now_s)
            return edited

    def delete_entry(self, home_id: str, request: DeleteRequest, *, deadline_s: float) -> bool:
        """Remove one entry of this home; False if absent or its revision changed."""
        if not self._readable(home_id, deadline_s):
            return False
        with self._write(home_id, deadline_s) as conn:
            removed = delete_row(conn, request)
            res = "removed" if removed else "missing"
            insert_event(conn, request.audit_event, res, request.now_s)
            return removed

    def clear_collection(self, home_id: str, request: ClearRequest, *, deadline_s: float) -> int:
        """Remove all entries in one collection atomically; return how many were removed."""
        if not self._readable(home_id, deadline_s):
            return 0
        with self._write(home_id, deadline_s) as conn:
            removed = clear_rows(conn, request)
            insert_event(
                conn, request.audit_event, "removed" if removed else "missing", request.now_s
            )
            return removed

    def undo_request(self, home_id: str, request: UndoRequest, *, deadline_s: float) -> UndoOutcome:
        """Remove the entry a receipt made, unless it changed, expired or is elsewhere."""
        if not self._readable(home_id, deadline_s):
            return UndoOutcome(undone=False, reason="missing")
        with self._write(home_id, deadline_s) as conn:
            outcome = undo_row(conn, request)
            insert_event(conn, request.audit_event, outcome.reason, request.now_s)
            return outcome

    def undo_entry(
        self, home_id: str, receipt_id: str, *, now_s: float, max_age_s: float, deadline_s: float
    ) -> UndoOutcome:
        """Undo by receipt within max_age_s, as undo_request with no collection."""
        req = UndoRequest(receipt_id=receipt_id, now_s=now_s, max_age_s=max_age_s)
        return self.undo_request(home_id, req, deadline_s=deadline_s)

    def put_kv(
        self, home_id: str, namespace: str, key: str, value: str, *, deadline_s: float
    ) -> None:
        """Save one setting of this home, replacing any value under the same key."""
        with self._write(home_id, deadline_s) as conn:
            put_kv_row(conn, namespace, key, value)

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        """Save one setting only if it still holds ``expected``, in one step; True if it wrote."""
        with self._write(home_id, deadline_s) as conn:
            return put_kv_row_if(conn, request)

    def get_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> str | None:
        """Return one setting of this home, or None."""
        if not self._readable(home_id, deadline_s):
            return None
        with self._read(home_id, deadline_s) as conn:
            return kv_row(conn, namespace, key)

    def delete_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> bool:
        """Delete one setting of this home; False if it was not there."""
        if not self._readable(home_id, deadline_s):
            return False
        with self._write(home_id, deadline_s) as conn:
            cur = conn.execute("DELETE FROM kv WHERE namespace = ? AND key = ?", (namespace, key))
            return int(cur.rowcount) > 0

    def log_event(
        self, home_id: str, event_type: str, detail: str, *, now_s: float, deadline_s: float
    ) -> None:
        """Write one log line for this home."""
        with self._write(home_id, deadline_s) as conn:
            insert_raw_event(conn, event_type, detail, now_s)

    def read_events(self, home_id: str, *, deadline_s: float) -> list[AuditEvent]:
        """Return this home's log lines, oldest first."""
        if not self._readable(home_id, deadline_s):
            return []
        with self._read(home_id, deadline_s) as conn:
            return event_rows(conn)

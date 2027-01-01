"""Rows the SQLCipher store reads and writes: log lines, undo and settings (ADP-1).

Each runs on a connection the store has opened, inside its write when it writes; nothing
here opens a connection or commits (ADP-3).
"""

import uuid
from typing import TYPE_CHECKING

from harness.ports.storage import (
    AuditEvent,
    ClearRequest,
    DeleteRequest,
    EditRequest,
    PutIfRequest,
    UndoOutcome,
    UndoRequest,
    audit_detail,
    normalize_fold,
)

if TYPE_CHECKING:
    from sqlite3 import Connection


def insert_event(
    conn: "Connection", audit_event: tuple[str, str] | None, result: str, now_s: float
) -> None:
    """Write a request's one log line with its outcome, if it carries an audit event."""
    if audit_event is not None:
        insert_raw_event(conn, audit_event[0], audit_detail(audit_event[1], result), now_s)


def insert_raw_event(conn: "Connection", event_type: str, detail: str, now_s: float) -> None:
    """Write one log line as given."""
    event_id = f"ev-{uuid.uuid4().hex[:12]}"
    conn.execute(
        "INSERT INTO events (event_id, event_type, detail, created_at) VALUES (?, ?, ?, ?)",
        (event_id, event_type, detail, now_s),
    )


def edit_row(conn: "Connection", request: EditRequest) -> bool:
    """Update one entry row in place and bump its revision; True if a row matched."""
    params: tuple[object, ...] = (
        request.new_value,
        normalize_fold(request.new_value),
        request.now_s,
        request.collection,
        request.entry_id,
    )
    sql = (
        "UPDATE entries SET value = ?, value_fold = ?, modified_at = ?, revision = revision + 1 "
        "WHERE collection = ? AND entry_id = ?"
    )
    if request.expected_revision is not None:
        sql += " AND revision = ?"
        params = (*params, request.expected_revision)
    cur = conn.execute(sql, params)
    return int(cur.rowcount) > 0


def delete_row(conn: "Connection", request: DeleteRequest) -> bool:
    """Delete one entry row from a collection if present and at expected revision."""
    if request.expected_revision is not None:
        cur = conn.execute(
            "DELETE FROM entries WHERE collection = ? AND entry_id = ? AND revision = ?",
            (request.collection, request.entry_id, request.expected_revision),
        )
    else:
        cur = conn.execute(
            "DELETE FROM entries WHERE collection = ? AND entry_id = ?",
            (request.collection, request.entry_id),
        )
    return int(cur.rowcount) > 0


def clear_rows(conn: "Connection", request: ClearRequest) -> int:
    """Delete all entry rows in one collection; return how many rows matched."""
    cur = conn.execute("DELETE FROM entries WHERE collection = ?", (request.collection,))
    return int(cur.rowcount)


def undo_row(conn: "Connection", request: UndoRequest) -> UndoOutcome:
    """Remove the entry a receipt made, keeping the receipt and its first words."""
    row = conn.execute(
        "SELECT created_at, revision, collection FROM entries WHERE receipt_id = ?",
        (request.receipt_id,),
    ).fetchone()
    if row is None:
        return UndoOutcome(undone=False, reason="missing")
    if request.collection and str(row[2]) != request.collection:
        return UndoOutcome(undone=False, reason="wrong_collection")
    if request.now_s - float(row[0]) > request.max_age_s:
        return UndoOutcome(undone=False, reason="expired")
    if int(row[1]) != 1:
        return UndoOutcome(undone=False, reason="changed")
    conn.execute(
        "INSERT INTO undone_receipts (receipt_id, collection, first_fold) "
        "SELECT receipt_id, collection, first_fold FROM entries WHERE receipt_id = ?",
        (request.receipt_id,),
    )
    conn.execute("DELETE FROM entries WHERE receipt_id = ?", (request.receipt_id,))
    return UndoOutcome(undone=True, reason="removed")


def kv_row(conn: "Connection", namespace: str, key: str) -> str | None:
    """Return one setting, or None when there is no row."""
    row = conn.execute(
        "SELECT value FROM kv WHERE namespace = ? AND key = ?", (namespace, key)
    ).fetchone()
    return None if row is None else str(row[0])


def put_kv_row(conn: "Connection", namespace: str, key: str, value: str) -> None:
    """Write one setting over whatever it holds."""
    conn.execute(
        "INSERT INTO kv (namespace, key, value) VALUES (?, ?, ?) "
        "ON CONFLICT(namespace, key) DO UPDATE SET value = excluded.value",
        (namespace, key, value),
    )


def put_kv_row_if(conn: "Connection", request: PutIfRequest) -> bool:
    """Write one setting only if it holds the value expected (None: no row); True if written."""
    if kv_row(conn, request.namespace, request.key) != request.expected:
        return False
    put_kv_row(conn, request.namespace, request.key, request.value)
    return True


def event_rows(conn: "Connection") -> list[AuditEvent]:
    """Return the home's log lines, oldest first."""
    rows = conn.execute(
        "SELECT event_id, event_type, detail, created_at FROM events ORDER BY rowid ASC"
    ).fetchall()
    return [
        AuditEvent(
            event_id=str(r[0]), event_type=str(r[1]), detail=str(r[2]), created_at=float(r[3])
        )
        for r in rows
    ]

"""Rows the SQLCipher store writes inside a write: log lines, undo, conditional settings.

Each runs inside a write the store has already begun; nothing here opens a connection or
commits (ADP-3).
"""

import uuid
from typing import TYPE_CHECKING

from harness.ports.storage import PutIfRequest, UndoOutcome, UndoRequest, audit_detail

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


def put_kv_row_if(conn: "Connection", request: PutIfRequest) -> bool:
    """Write one setting only if it holds the value expected (None: no row); True if written."""
    row = conn.execute(
        "SELECT value FROM kv WHERE namespace = ? AND key = ?", (request.namespace, request.key)
    ).fetchone()
    if (None if row is None else str(row[0])) != request.expected:
        return False
    conn.execute(
        "INSERT INTO kv (namespace, key, value) VALUES (?, ?, ?) "
        "ON CONFLICT(namespace, key) DO UPDATE SET value = excluded.value",
        (request.namespace, request.key, request.value),
    )
    return True

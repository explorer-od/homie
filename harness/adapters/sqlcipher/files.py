"""Home files, erase marks and error names for the SQLCipher store (ADP-1, REC-4).

Nothing here touches the database library: the store owns every connection (ADP-3).
"""

import os
import uuid
from pathlib import Path

from harness.ports.errors import (
    PortError,
    PortTimeoutError,
    StorageCorruptError,
    StorageError,
    StorageFullError,
)

MIN_MASTER_KEY_LEN = 16
FILE_SUFFIXES = ("", "-wal", "-shm")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS entries (
    entry_id TEXT PRIMARY KEY,
    collection TEXT NOT NULL,
    value TEXT NOT NULL,
    value_fold TEXT NOT NULL,  -- the words now, folded: dedupe compares these
    first_fold TEXT NOT NULL,  -- the words first sent with the receipt: a repeat is judged by these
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


def check_deadline(deadline_s: float) -> None:
    """Raise PortTimeoutError when no time is left for a storage call."""
    if deadline_s <= 0:
        raise PortTimeoutError("storage deadline exceeded")


def map_db_error(exc: Exception) -> PortError:
    """Name a database library error as the port's error, never echoing its text."""
    msg = str(exc).lower()
    if "full" in msg:
        return StorageFullError("storage full")
    if "locked" in msg or "busy" in msg:
        return PortTimeoutError("storage busy")
    return StorageCorruptError("storage file unreadable")


def delete_files(path: Path) -> None:
    """Delete a home file and its WAL and shared-memory files, if they are there."""
    for suffix in FILE_SUFFIXES:
        Path(f"{path}{suffix}").unlink(missing_ok=True)


def _fsync(path: Path, flags: int) -> None:
    fd = os.open(path, flags, 0o600)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_mark(mark: Path, data_dir: Path) -> None:
    """Durably write an erase mark, or raise StorageError and leave no mark."""
    draft = mark.with_name(f".{mark.name}.{uuid.uuid4().hex}")
    try:
        _fsync(draft, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
        draft.replace(mark)
        _fsync(data_dir, os.O_RDONLY)
    except OSError:
        draft.unlink(missing_ok=True)
        raise StorageError("home could not be marked erased") from None

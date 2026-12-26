"""The layout of a home file, and how files of earlier versions are brought to it (ADP-1, REC-4).

Each home file records its layout in ``PRAGMA user_version``. Files written before the
layout was numbered carry 0 and are told apart by their columns. Upgrades only add: they
run in one write before the file serves anything, and a layout this code does not know is
refused by name. The first version kept erased homes in one shared list, read here once.

Nothing here opens a connection: the store owns every one (ADP-3).
"""

import re
from typing import TYPE_CHECKING

from harness.ports.errors import StorageError

if TYPE_CHECKING:
    from sqlite3 import Connection

SCHEMA_VERSION = 3

# An undo keeps its receipt and the words first sent with it.
UNDONE_RECEIPTS_SQL = (
    "CREATE TABLE IF NOT EXISTS undone_receipts "
    "(receipt_id TEXT PRIMARY KEY, collection TEXT NOT NULL, first_fold TEXT NOT NULL)"
)

SCHEMA_SQL = f"""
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
{UNDONE_RECEIPTS_SQL};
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
PRAGMA user_version = {SCHEMA_VERSION};
"""

# What a receipt carried first, whether its entry is still there or was undone ('' then).
RECEIPT_SQL = (
    "SELECT entry_id, collection, first_fold FROM entries WHERE receipt_id = ? "
    "UNION ALL SELECT '', collection, first_fold FROM undone_receipts WHERE receipt_id = ?"
)

# Steps from layout n to n + 1. Layout 1 kept no first words: the best known are the words
# now, which is what that version compared a repeat with.
_UPGRADES: dict[int, tuple[str, ...]] = {
    1: (
        "ALTER TABLE entries ADD COLUMN first_fold TEXT NOT NULL DEFAULT ''",
        "UPDATE entries SET first_fold = value_fold",
    ),
    2: (UNDONE_RECEIPTS_SQL,),
}

OLD_ERASE_LIST = "_tombstones.db"
OLD_ERASE_LIST_SCOPE = "__homie_tombstones__"
_HOME_HASH = re.compile("[0-9a-f]{64}")


def _layout(conn: "Connection") -> int:
    version = int(conn.execute("PRAGMA user_version").fetchone()[0])
    if version:
        return version
    columns = {str(row[1]) for row in conn.execute("PRAGMA table_info(entries)")}
    if not columns:
        raise StorageError("storage file has an unknown layout")
    return 2 if "first_fold" in columns else 1


def upgrade(conn: "Connection") -> None:
    """Bring a home file to this layout in one write, or raise StorageError and change nothing."""
    if int(conn.execute("PRAGMA user_version").fetchone()[0]) == SCHEMA_VERSION:
        return
    conn.execute("BEGIN IMMEDIATE")
    layout = _layout(conn)
    if layout > SCHEMA_VERSION:
        raise StorageError("storage file is from a newer version")
    for step in range(layout, SCHEMA_VERSION):
        for statement in _UPGRADES[step]:
            conn.execute(statement)
    conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    conn.execute("COMMIT")


def old_erased_slugs(conn: "Connection") -> list[str]:
    """The file names of the homes in the first version's erase list, checked one by one."""
    hashes = [str(row[0]) for row in conn.execute("SELECT home_hash FROM tombstones")]
    if not all(_HOME_HASH.fullmatch(home_hash) for home_hash in hashes):
        raise StorageError("old erase list could not be read")
    return [home_hash[:24] for home_hash in hashes]

"""How a connection to a home's file is opened, also on a disk without any room (ADP-1).

In WAL mode, SQLite shares an index of the latest changes through a small file of its own, made
anew each time. On a full disk that file can't be made, so nothing could be read either. Then the
connection keeps the index in memory instead. It has the home's file to itself for as long as it is
open, so others wait for their turn. Changes left beside the file by a power failure are read too.
"""

import time
from collections.abc import Callable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import sqlite3

SHARED, ALONE = "NORMAL", "EXCLUSIVE"  # what SQLite calls the two ways to lock a file
NO_ROOM_TO_SHARE = ("SQLITE_IOERR_SHMOPEN", "SQLITE_IOERR_SHMSIZE")
TURN_S = 0.005  # how often a connection that waits for its turn asks again


def make_ready(conn: "sqlite3.Connection", key_hex: str, locking: str) -> None:
    """Give the connection its key and set its journal; ``ALONE`` takes the file for itself."""
    conn.isolation_level = None
    conn.execute(f"PRAGMA key = \"x'{key_hex}'\"")
    if locking == ALONE:
        # Two that each hold a part of the file would wait for each other. Fail, and ask again.
        conn.execute("PRAGMA busy_timeout = 0")
    conn.execute(f"PRAGMA locking_mode = {locking}")
    conn.execute("PRAGMA journal_mode = WAL")
    if locking == ALONE:
        conn.execute("SELECT count(*) FROM sqlite_master")  # takes the file now, or says it can't


def _name_of(exc: Exception) -> str:
    return getattr(exc, "sqlite_errorname", "")


def open_with_or_without_room[T](opened: Callable[[str], T], deadline_s: float) -> T:
    """Open as usual; if the disk has no room for that, open alone once it is our turn."""
    until = time.monotonic() + deadline_s
    try:
        return opened(SHARED)
    except Exception as exc:
        if _name_of(exc) not in NO_ROOM_TO_SHARE:
            raise
    while True:
        try:
            return opened(ALONE)
        except Exception as exc:
            if _name_of(exc) != "SQLITE_BUSY" or time.monotonic() >= until:
                raise
        time.sleep(TURN_S)

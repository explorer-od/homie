"""Real SQLCipher store on a disk without a byte left (ADP-1, REC-2).

The operating system refuses every byte a file would grow by, as a full disk does.
"""

import hashlib
import hmac
import os
import resource
import subprocess
import sys
import time
from collections.abc import Callable, Generator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path

import pytest

from harness.adapters.sqlcipher import store as store_mod
from harness.adapters.sqlcipher.opening import open_with_or_without_room
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.ports.errors import PortTimeoutError
from harness.ports.storage import AppendRequest

KEY = "first-invented-main-key-0123"
ON_TIME_S, SHORT_WAIT_S = 5.0, 0.05
CUT_OFF = f"""
import os, sys
from pathlib import Path
from harness.adapters.sqlcipher.store import SqlCipherStore
store = SqlCipherStore(Path(sys.argv[1]), {KEY!r})
store.put_kv("home-a", "notes", "last", "kept", deadline_s=5.0)
with store._read("home-a", 5.0) as conn:
    store.put_kv("home-a", "notes", "last", "newer", deadline_s=5.0)
    os._exit(0)
"""


@contextmanager
def no_room(left: int = 0) -> Generator[None]:
    """While this holds, no file can grow past the bytes left."""
    before = resource.getrlimit(resource.RLIMIT_FSIZE)
    resource.setrlimit(resource.RLIMIT_FSIZE, (left, before[1]))
    try:
        yield
    finally:
        resource.setrlimit(resource.RLIMIT_FSIZE, before)


def _store(folder: Path) -> SqlCipherStore:
    store = SqlCipherStore(folder, KEY)
    store.put_kv("home-a", "notes", "last", "kept", deadline_s=ON_TIME_S)
    for number in range(3):
        asked = AppendRequest(
            "c1", f"thing {number}", dedupe=False, receipt_id=f"r{number}", now_s=1.0
        )
        store.append_entry("home-a", asked, deadline_s=ON_TIME_S)
    return store


def _read(store: SqlCipherStore) -> tuple[str | None, int]:
    listed = store.list_entries("home-a", "c1", deadline_s=ON_TIME_S)
    return store.get_kv("home-a", "notes", "last", deadline_s=ON_TIME_S), len(listed)


@pytest.mark.parametrize("left", [0, 100])
def test_adp1_what_is_stored_can_be_read_without_any_room(tmp_path: Path, left: int) -> None:
    store = _store(tmp_path)
    with no_room(left):
        assert _read(store) == ("kept", 3)
        assert _read(SqlCipherStore(tmp_path, KEY)) == ("kept", 3)
    assert _read(store) == ("kept", 3)
    store.put_kv("home-a", "notes", "last", "newer", deadline_s=ON_TIME_S)
    assert _read(store) == ("newer", 3)


def test_adp1_many_can_read_at_once_without_any_room(tmp_path: Path) -> None:
    store = _store(tmp_path)
    with no_room(), ThreadPoolExecutor(16) as pool:
        found = [pool.submit(_read, store) for _ in range(64)]
        assert {each.result() for each in found} == {("kept", 3)}


def test_rec2_a_change_a_power_failure_left_beside_the_file_is_read_without_any_room(
    tmp_path: Path,
) -> None:
    """The last change is not in the home's file yet. Nobody may be shown the one before it."""
    subprocess.run([sys.executable, "-c", CUT_OFF, str(tmp_path)], check=True, env=dict(os.environ))
    [beside] = tmp_path.glob("*.db-wal")
    assert beside.stat().st_size
    for shared in tmp_path.glob("*.db-shm"):
        shared.unlink()  # gone after a restart of the computer
    store = SqlCipherStore(tmp_path, KEY)
    with no_room():
        assert store.get_kv("home-a", "notes", "last", deadline_s=ON_TIME_S) == "newer"
    assert store.get_kv("home-a", "notes", "last", deadline_s=ON_TIME_S) == "newer"


def test_adp1_a_reader_that_waits_for_its_turn_without_room_gives_up_in_time(
    tmp_path: Path,
) -> None:
    store = _store(tmp_path)
    key = hmac.new(KEY.encode(), b"home-a", hashlib.sha256).hexdigest()
    other = store_mod.sqlcipher3.connect(str(store.db_path("home-a")), isolation_level=None)
    with closing(other), no_room():
        other.execute(f"PRAGMA key = \"x'{key}'\"")
        other.execute("PRAGMA locking_mode = EXCLUSIVE")
        assert other.execute("SELECT count(*) FROM entries").fetchone() == (3,)
        with pytest.raises(PortTimeoutError):
            store.get_kv("home-a", "notes", "last", deadline_s=SHORT_WAIT_S)
    assert _read(store) == ("kept", 3)


class _NamedError(Exception):
    """An error as the database library gives it, with a name."""

    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.sqlite_errorname = name


def test_adp1_only_a_missing_room_is_tried_another_way_and_never_for_ever() -> None:
    tried: list[str] = []

    def always(*names: str) -> Callable[[str], object]:
        def opened(locking: str) -> object:
            tried.append(locking)
            raise _NamedError(names[locking != "NORMAL"])

        return opened

    with pytest.raises(_NamedError, match="NOTADB"):
        open_with_or_without_room(always("SQLITE_NOTADB", ""), ON_TIME_S)
    assert tried == ["NORMAL"]
    with pytest.raises(_NamedError, match="NOTADB"):
        open_with_or_without_room(always("SQLITE_IOERR_SHMSIZE", "SQLITE_NOTADB"), ON_TIME_S)
    assert tried == ["NORMAL", "NORMAL", "EXCLUSIVE"]
    # Someone else has the file all the time.
    began = time.monotonic()
    with pytest.raises(_NamedError, match="BUSY"):
        open_with_or_without_room(always("SQLITE_IOERR_SHMOPEN", "SQLITE_BUSY"), SHORT_WAIT_S)
    assert SHORT_WAIT_S <= time.monotonic() - began < ON_TIME_S

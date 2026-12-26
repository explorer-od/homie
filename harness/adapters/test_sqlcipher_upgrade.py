"""Real SQLCipher store: files written by an earlier version of this store (ADP-1, REC-4).

The layouts below are copied by hand from earlier heads of this store, so the test keeps
working whatever the store's own code says now.
"""

import hashlib
import hmac
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from harness.adapters.sqlcipher import store as store_mod
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.ports.errors import HomeErasedError, ReceiptConflictError, StorageError
from harness.ports.storage import AppendRequest, UndoRequest

MASTER = "test-master-secret-upgrade-0003"
ON_TIME_S = 5.0
AT_ONCE = 8

# The home file before the words first sent were kept (no first_fold column).
WORDS_NOW_ONLY_SQL = """
CREATE TABLE entries (
    entry_id TEXT PRIMARY KEY,
    collection TEXT NOT NULL,
    value TEXT NOT NULL,
    value_fold TEXT NOT NULL,
    receipt_id TEXT NOT NULL UNIQUE,
    created_at REAL NOT NULL,
    modified_at REAL NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE kv (namespace TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,
    PRIMARY KEY (namespace, key));
CREATE TABLE events (event_id TEXT PRIMARY KEY, event_type TEXT NOT NULL,
    detail TEXT NOT NULL, created_at REAL NOT NULL);
"""

# The home file that kept the words first sent, but no receipt of an undone entry.
FIRST_WORDS_SQL = WORDS_NOW_ONLY_SQL.replace(
    "value_fold TEXT NOT NULL,", "value_fold TEXT NOT NULL,\n    first_fold TEXT NOT NULL,"
)

# The first version kept every erased home in one shared list, under its own key.
OLD_ERASE_LIST = "_tombstones.db"
OLD_ERASE_LIST_SCOPE = "__homie_tombstones__"
OLD_ERASE_LIST_SQL = "CREATE TABLE tombstones (home_hash TEXT PRIMARY KEY);"


def _key(scope: str) -> str:
    return hmac.new(MASTER.encode(), scope.encode(), hashlib.sha256).hexdigest()


def _home_file(data_dir: Path, home_id: str) -> Path:
    return data_dir / f"{hashlib.sha256(home_id.encode()).hexdigest()[:24]}.db"


Row = tuple[str, tuple[object, ...]]


def _write_old(path: Path, scope: str, ddl: str, *rows: Row) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = store_mod.sqlcipher3.connect(str(path), isolation_level=None)
    try:
        conn.execute(f"PRAGMA key = \"x'{_key(scope)}'\"")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(ddl)
        for sql, params in rows:
            conn.execute(sql, params)
    finally:
        conn.close()


OLD_ENTRY = ("e-old", "c1", "Milk", "milk", "r-old", 10.0, 10.0)
OLD_ENTRY_SQL = (
    "INSERT INTO entries (entry_id, collection, value, value_fold, receipt_id, created_at, "
    "modified_at) VALUES (?, ?, ?, ?, ?, ?, ?)"
)
OLD_ENTRY_WITH_FIRST_WORDS_SQL = (
    "INSERT INTO entries (entry_id, collection, value, value_fold, receipt_id, created_at, "
    "modified_at, first_fold) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
)


def _old_home(data_dir: Path, ddl: str, *, first_words: bool = False) -> None:
    entry: Row = (
        (OLD_ENTRY_WITH_FIRST_WORDS_SQL, (*OLD_ENTRY, "milk"))
        if first_words
        else (OLD_ENTRY_SQL, OLD_ENTRY)
    )
    _write_old(
        _home_file(data_dir, "home-1"),
        "home-1",
        ddl,
        entry,
        ("INSERT INTO kv (namespace, key, value) VALUES (?, ?, ?)", ("ns", "k", "v")),
        ("INSERT INTO events VALUES (?, ?, ?, ?)", ("ev-old", "add", "c1 result=added", 10.0)),
    )


def _add(store: SqlCipherStore, value: str, receipt: str, home_id: str = "home-1") -> object:
    request = AppendRequest("c1", value, dedupe=True, receipt_id=receipt, now_s=20.0)
    return store.append_entry(home_id, request, deadline_s=ON_TIME_S)


def _values(store: SqlCipherStore) -> list[str]:
    return [e.value for e in store.list_entries("home-1", "c1", deadline_s=ON_TIME_S)]


def _assert_serves_the_old_home(store: SqlCipherStore) -> None:
    assert _values(store) == ["Milk"]
    assert store.get_kv("home-1", "ns", "k", deadline_s=ON_TIME_S) == "v"
    assert store.read_events("home-1", deadline_s=ON_TIME_S)[0].detail == "c1 result=added"
    again = AppendRequest("c1", "milk", dedupe=False, receipt_id="r-old", now_s=20.0)
    assert store.append_entry("home-1", again, deadline_s=ON_TIME_S).entry_id == "e-old"
    made = _add(store, "bread", "r-new")
    assert getattr(made, "added", False)
    # A replay after undo follows the rule of this version.
    undo = UndoRequest("r-new", now_s=21.0, max_age_s=600.0)
    assert store.undo_request("home-1", undo, deadline_s=ON_TIME_S).undone
    replay = _add(store, "bread", "r-new")
    assert (getattr(replay, "added", True), getattr(replay, "entry_id", "?")) == (False, "")
    with pytest.raises(ReceiptConflictError):
        _add(store, "soap", "r-new")
    assert _values(store) == ["Milk"]


def test_adp1_upgrade_from_previous_store(tmp_path: Path) -> None:
    _old_home(tmp_path, WORDS_NOW_ONLY_SQL)
    erased = hashlib.sha256(b"home-2").hexdigest()
    _write_old(
        tmp_path / OLD_ERASE_LIST,
        OLD_ERASE_LIST_SCOPE,
        OLD_ERASE_LIST_SQL,
        ("INSERT INTO tombstones (home_hash) VALUES (?)", (erased,)),
    )
    store = SqlCipherStore(tmp_path, MASTER)
    _assert_serves_the_old_home(store)
    for at_work in (store, SqlCipherStore(tmp_path, MASTER)):
        assert at_work.is_home_erased("home-2", deadline_s=ON_TIME_S)
        assert not at_work.is_home_erased("home-1", deadline_s=ON_TIME_S)
        with pytest.raises(HomeErasedError):
            _add(at_work, "late", "r-late", home_id="home-2")
        assert at_work.list_entries("home-2", "c1", deadline_s=ON_TIME_S) == []


def _assert_serves_the_old_home_again(store: SqlCipherStore) -> None:
    assert _values(store) == ["Milk"]
    replay = _add(store, "bread", "r-new")
    assert (getattr(replay, "added", True), getattr(replay, "entry_id", "?")) == (False, "")


def test_adp1_upgrade_from_the_store_that_kept_first_words(tmp_path: Path) -> None:
    _old_home(tmp_path, FIRST_WORDS_SQL, first_words=True)
    _assert_serves_the_old_home(SqlCipherStore(tmp_path, MASTER))
    _assert_serves_the_old_home_again(SqlCipherStore(tmp_path, MASTER))


def _at_once(count: int, work: Callable[[int], object]) -> list[str]:
    with ThreadPoolExecutor(max_workers=count) as pool:
        futures = [pool.submit(work, i) for i in range(count)]
    return [type(e).__name__ for f in futures if (e := f.exception()) is not None]


def test_adp1_writers_at_once_upgrade_an_old_home_file_once(tmp_path: Path) -> None:
    _old_home(tmp_path, WORDS_NOW_ONLY_SQL)
    stores = [SqlCipherStore(tmp_path, MASTER) for _ in range(AT_ONCE)]
    errors = _at_once(AT_ONCE, lambda i: _add(stores[i], f"item-{i}", f"r-{i}"))
    assert errors == []
    assert sorted(_values(stores[0])) == sorted(["Milk", *(f"item-{i}" for i in range(AT_ONCE))])


def _newer_home(data_dir: Path) -> None:
    _old_home(data_dir, f"{FIRST_WORDS_SQL}\nPRAGMA user_version = 99;", first_words=True)


def _home_without_entries(data_dir: Path) -> None:
    _write_old(_home_file(data_dir, "home-1"), "home-1", WORDS_NOW_ONLY_SQL.split(");", 1)[1])


@pytest.mark.parametrize("make_home", [_newer_home, _home_without_entries])
def test_adp1_a_home_file_of_a_layout_it_does_not_know_is_refused_by_name(
    tmp_path: Path, make_home: Callable[[Path], None]
) -> None:
    make_home(tmp_path)
    store = SqlCipherStore(tmp_path, MASTER)
    for attempt in (lambda: _add(store, "bread", "r-new"), lambda: _values(store)):
        with pytest.raises(StorageError) as refused:
            attempt()
        assert type(refused.value) is StorageError
    assert _home_file(tmp_path, "home-1").exists()


def _damaged_erase_list(data_dir: Path) -> None:
    (data_dir / OLD_ERASE_LIST).write_bytes(b"damaged" * 1000)


def _erase_list_with_a_bad_entry(data_dir: Path) -> None:
    bad = ("INSERT INTO tombstones (home_hash) VALUES (?)", ("../../outside",))
    _write_old(data_dir / OLD_ERASE_LIST, OLD_ERASE_LIST_SCOPE, OLD_ERASE_LIST_SQL, bad)


@pytest.mark.parametrize("make_list", [_damaged_erase_list, _erase_list_with_a_bad_entry])
def test_rec4_an_old_erase_list_that_cannot_be_read_stops_the_store_at_start(
    tmp_path: Path, make_list: Callable[[Path], None]
) -> None:
    make_list(tmp_path)
    with pytest.raises(StorageError) as refused:
        SqlCipherStore(tmp_path, MASTER)
    assert type(refused.value) is StorageError
    assert (tmp_path / OLD_ERASE_LIST).exists()

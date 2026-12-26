"""Real SQLCipher store: two homes set up differently share one receipt (ADP-1, REC-4, R12).

The receipt is undone in one home only. Restarts, a second store open on the same folder at
the same time, writers in two processes and a home file of an earlier layout must keep the
other home's entry, settings, log lines and receipt as they were.
"""

import hashlib
import hmac
import multiprocessing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from harness.adapters.sqlcipher import store as store_mod
from harness.adapters.sqlcipher.schema import UNDONE_RECEIPTS_SQL
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.adapters.test_sqlcipher_upgrade import (
    MASTER,
    OLD_ENTRY_SQL,
    WORDS_NOW_ONLY_SQL,
)
from harness.ports.errors import ReceiptConflictError, StorageError
from harness.ports.storage import AppendRequest, UndoRequest, normalize_fold

ON_TIME_S = 5.0
SHARED = "r-shared"
PER_PROCESS = 6
KV_SQL = "INSERT INTO kv (namespace, key, value) VALUES (?, ?, ?)"


@dataclass(frozen=True)
class Home:
    """One home's own collection, words and settings, unlike the other's."""

    home_id: str
    collection: str
    shared_words: str
    other_words: str
    settings: tuple[tuple[str, str, str], ...]


HOME_EN = Home(
    "home-en",
    "shopping",
    "Milk",
    "bread",
    (("settings", "language", "en"), ("patches", "kitchen", "screen"), ("items", "lists", "on")),
)
HOME_HI = Home(
    "home-hi",
    "kirana-suchi",
    "दूध",
    "साबुन",
    (
        ("settings", "language", "hi-IN"),
        ("patches", "bathroom", "speaker"),
        ("items", "notes", "on"),
    ),
)
HOMES = (HOME_EN, HOME_HI)
Held = tuple[list[tuple[str, str, str]], dict[tuple[str, str], str | None], list[str]]
Seen = dict[str, Held]


def _add(store: SqlCipherStore, home: Home, words: str, receipt: str, now_s: float) -> object:
    request = AppendRequest(
        home.collection,
        words,
        dedupe=True,
        receipt_id=receipt,
        now_s=now_s,
        audit_event=("list.add", home.collection),
    )
    return store.append_entry(home.home_id, request, deadline_s=ON_TIME_S)


def _outcome(made: object) -> tuple[object, object]:
    return getattr(made, "added", "?"), getattr(made, "entry_id", "?")


def _undo(store: SqlCipherStore, home: Home, now_s: float) -> str:
    undo = UndoRequest(SHARED, now_s, 600.0, home.collection, ("list.undo", home.collection))
    return store.undo_request(home.home_id, undo, deadline_s=ON_TIME_S).reason


def _seen(store: SqlCipherStore) -> Seen:
    """What each home holds: its entries, its settings and its log lines."""
    seen: Seen = {}
    for home in HOMES:
        entries = store.list_entries(home.home_id, home.collection, deadline_s=ON_TIME_S)
        settings = {
            (ns, key): store.get_kv(home.home_id, ns, key, deadline_s=ON_TIME_S)
            for ns, key, _ in (*HOME_EN.settings, *HOME_HI.settings)
        }
        events = [e.detail for e in store.read_events(home.home_id, deadline_s=ON_TIME_S)]
        seen[home.home_id] = (
            [(e.entry_id, e.value, e.receipt_id) for e in entries],
            settings,
            events,
        )
    return seen


def _settings_of(home: Home) -> dict[tuple[str, str], str | None]:
    own = {(ns, key): value for ns, key, value in home.settings}
    return {(ns, key): own.get((ns, key)) for ns, key, _ in (*HOME_EN.settings, *HOME_HI.settings)}


def _interleave(
    store: SqlCipherStore,
    made: dict[str, str],
    order: tuple[Home, ...] = (HOME_EN, HOME_HI, HOME_HI, HOME_EN, HOME_HI),
) -> None:
    """Writes of both homes mixed; a home not yet in ``made`` gets the shared receipt first."""
    for step, home in enumerate(order):
        if home.home_id not in made:
            first = _add(store, home, home.shared_words, SHARED, 10.0 + step)
            made[home.home_id] = str(getattr(first, "entry_id", ""))
            for ns, key, value in home.settings:
                store.put_kv(home.home_id, ns, key, value, deadline_s=ON_TIME_S)
        else:
            _add(store, home, f"{home.other_words} {step}", f"r-{step}", 10.0 + step)
        store.log_event(home.home_id, "note", f"step {step}", now_s=10.0, deadline_s=ON_TIME_S)


def _undo_in_one(store: SqlCipherStore, undone: Home) -> Seen:
    """Undo the shared receipt in one home; the other home must not change at all."""
    before = _seen(store)
    assert _undo(store, undone, 30.0) == "removed"
    after = _seen(store)
    rows, settings, events = before[undone.home_id]
    kept_rows = [row for row in rows if row[2] != SHARED]
    assert len(kept_rows) == len(rows) - 1
    assert after[undone.home_id] == (
        kept_rows,
        settings,
        [*events, f"{undone.collection} result=removed"],
    )
    for home in HOMES:
        assert after[home.home_id][1] == _settings_of(home)
        if home != undone:
            assert after[home.home_id] == before[home.home_id]
            assert SHARED in [row[2] for row in after[home.home_id][0]]
    return after


def _replay_in_each(
    store: SqlCipherStore, made: dict[str, str], undone: Home, before: Seen
) -> Seen:
    """Replay the shared receipt in both homes: nothing in the undone one, the entry else."""
    for home in HOMES:
        replay = _add(store, home, home.shared_words, SHARED, 40.0)
        expected = "" if home == undone else made[home.home_id]
        assert _outcome(replay) == (False, expected)
    after = _seen(store)
    for home in HOMES:
        rows, settings, events = before[home.home_id]
        result = "undone" if home == undone else "existing"
        assert after[home.home_id] == (
            rows,
            settings,
            [*events, f"{home.collection} result={result}"],
        )
        assert (
            store.list_entries(
                home.home_id, (set(HOMES) - {home}).pop().collection, deadline_s=ON_TIME_S
            )
            == []
        )
    return after


@pytest.mark.parametrize("undone", HOMES, ids=lambda home: home.home_id)
def test_adp1_two_homes_with_one_receipt_keep_apart_through_undo_and_restart(
    tmp_path: Path, undone: Home
) -> None:
    store = SqlCipherStore(tmp_path, MASTER)
    made: dict[str, str] = {}
    _interleave(store, made)
    seen = _undo_in_one(store, undone)
    first, second = SqlCipherStore(tmp_path, MASTER), SqlCipherStore(tmp_path, MASTER)
    for at_work in (first, second, store, second):
        assert _seen(at_work) == seen
        seen = _replay_in_each(at_work, made, undone, seen)
    assert _undo(first, undone, 50.0) == "missing"


def _write_in_a_process(data_dir: str, tag: str, undone_id: str) -> None:
    """One process's writes, mixed over both homes, each followed by a replay of the shared one."""
    store = SqlCipherStore(Path(data_dir), MASTER)
    for i in range(PER_PROCESS):
        home = HOMES[i % len(HOMES)]
        assert _outcome(_add(store, home, f"{tag} {i}", f"r-{tag}-{i}", 60.0 + i))[0] is True
        replay = _add(store, home, home.shared_words, SHARED, 60.0 + i)
        assert _outcome(replay)[0] is False
        assert (_outcome(replay)[1] == "") == (home.home_id == undone_id)


def test_adp1_two_processes_writing_both_homes_keep_the_undone_and_the_kept_receipt(
    tmp_path: Path,
) -> None:
    store = SqlCipherStore(tmp_path, MASTER)
    made: dict[str, str] = {}
    _interleave(store, made)
    seen = _undo_in_one(store, HOME_HI)
    spawn = multiprocessing.get_context("spawn")
    workers = [
        spawn.Process(target=_write_in_a_process, args=(str(tmp_path), tag, HOME_HI.home_id))
        for tag in ("p1", "p2")
    ]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join(timeout=60.0)
    assert [worker.exitcode for worker in workers] == [0, 0]
    after = _seen(SqlCipherStore(tmp_path, MASTER))
    for index, home in enumerate(HOMES):
        rows, settings, events = seen[home.home_id]
        added = [
            f"{tag} {i}" for i in range(index, PER_PROCESS, len(HOMES)) for tag in ("p1", "p2")
        ]
        assert sorted(row[1] for row in after[home.home_id][0]) == sorted(
            [*(row[1] for row in rows), *added]
        )
        assert after[home.home_id][0][: len(rows)] == rows
        assert after[home.home_id][1] == settings
        assert len(after[home.home_id][2]) == len(events) + 2 * len(added)
    kept = [row for row in after[HOME_EN.home_id][0] if row[2] == SHARED]
    assert kept == [(made[HOME_EN.home_id], HOME_EN.shared_words, SHARED)]
    assert SHARED not in [row[2] for row in after[HOME_HI.home_id][0]]


def _write_old_home(data_dir: Path, home_id: str, *rows: tuple[str, tuple[object, ...]]) -> None:
    """Write a home file by hand in the first numbered layout, keyed as the store keys it."""
    name = hashlib.sha256(home_id.encode()).hexdigest()[:24]
    key = hmac.new(MASTER.encode(), home_id.encode(), hashlib.sha256).hexdigest()
    conn = store_mod.sqlcipher3.connect(str(data_dir / f"{name}.db"), isolation_level=None)
    try:
        conn.execute(f"PRAGMA key = \"x'{key}'\"")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(WORDS_NOW_ONLY_SQL)
        for sql, params in rows:
            conn.execute(sql, params)
    finally:
        conn.close()


def _old_home_hi(data_dir: Path) -> None:
    """Home-hi as the first numbered layout left it: its shared entry, settings and log line."""
    entry = (
        "e-old-hi",
        HOME_HI.collection,
        HOME_HI.shared_words,
        normalize_fold(HOME_HI.shared_words),
    )
    _write_old_home(
        data_dir,
        HOME_HI.home_id,
        (OLD_ENTRY_SQL, (*entry, SHARED, 9.0, 9.0)),
        *((KV_SQL, setting) for setting in HOME_HI.settings),
        ("INSERT INTO events VALUES (?, ?, ?, ?)", ("ev-old", "list.add", "old result=added", 9.0)),
    )


@pytest.mark.parametrize("undone", HOMES, ids=lambda home: home.home_id)
def test_adp1_an_upgraded_home_beside_a_new_home_keeps_apart_through_undo_and_restart(
    tmp_path: Path, undone: Home
) -> None:
    _old_home_hi(tmp_path)
    store = SqlCipherStore(tmp_path, MASTER)
    made = {HOME_HI.home_id: "e-old-hi"}
    _interleave(store, made)
    seen = _seen(store)
    assert seen[HOME_HI.home_id][0][0] == ("e-old-hi", HOME_HI.shared_words, SHARED)
    assert seen[HOME_HI.home_id][2][0] == "old result=added"
    seen = _undo_in_one(store, undone)
    first, second = SqlCipherStore(tmp_path, MASTER), SqlCipherStore(tmp_path, MASTER)
    for at_work in (second, first, second):
        assert _seen(at_work) == seen
        seen = _replay_in_each(at_work, made, undone, seen)
    with pytest.raises(ReceiptConflictError):
        _add(first, undone, "soap", SHARED, 70.0)
    assert _seen(first) == seen


def _cut_upgrades_short(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail the last upgrade step of a file, after its earlier steps ran in the same write."""
    real_connect = store_mod.sqlcipher3.connect

    def _opener(database: str, **kwargs: Any) -> object:
        inner = real_connect(database, **kwargs)

        class CutShort:
            def __getattr__(self, name: str) -> object:
                return getattr(inner, name)

            def execute(self, sql: str, params: tuple[object, ...] = ()) -> object:
                if sql == UNDONE_RECEIPTS_SQL:
                    raise store_mod.sqlcipher3.OperationalError("disk I/O error")
                return inner.execute(sql, params)

        return CutShort()

    monkeypatch.setattr(store_mod.sqlcipher3, "connect", _opener)


def test_adp1_an_upgrade_cut_short_leaves_the_old_home_whole_beside_the_new_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _old_home_hi(tmp_path)
    store = SqlCipherStore(tmp_path, MASTER)
    made = {HOME_HI.home_id: "e-old-hi"}
    _cut_upgrades_short(monkeypatch)
    for _ in range(2):
        _interleave(store, made, (HOME_EN,))
        with pytest.raises(StorageError):
            _add(store, HOME_HI, HOME_HI.other_words, "r-cut", 11.0)
        with pytest.raises(StorageError):
            store.list_entries(HOME_HI.home_id, HOME_HI.collection, deadline_s=ON_TIME_S)
    monkeypatch.undo()
    first, second = SqlCipherStore(tmp_path, MASTER), SqlCipherStore(tmp_path, MASTER)
    seen = _seen(second)
    assert seen[HOME_HI.home_id] == (
        [("e-old-hi", HOME_HI.shared_words, SHARED)],
        _settings_of(HOME_HI),
        ["old result=added"],
    )
    assert [row[2] for row in seen[HOME_EN.home_id][0]] == [SHARED, "r-0"]
    seen = _undo_in_one(first, HOME_HI)
    _replay_in_each(second, made, HOME_HI, seen)

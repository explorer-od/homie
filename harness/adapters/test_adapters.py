"""Tests for harness/adapters (ADP-1, ADP-2, ADP-3, REC-6 on real SQLCipher)."""

import ast
import hashlib
import hmac
import shutil
import stat
from pathlib import Path

import pytest

from harness.adapters.sqlcipher import store as store_mod
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.ports.errors import (
    PortTimeoutError,
    ReceiptConflictError,
    StorageCorruptError,
    StorageFullError,
)
from harness.ports.storage import AppendRequest, EditRequest, UndoRequest
from harness.ports.test_shared import run_store_contract_tests

MASTER_A = "test-master-secret-alpha-0001"
MASTER_B = "test-master-secret-beta-0002"
PLANTED_WORD = "PLANTED_PRIVATE_TOKEN_7741"


def test_adp1_sqlcipher_adapter_passes_shared_store_contract_tests(tmp_path: Path) -> None:
    run_store_contract_tests(lambda: SqlCipherStore(tmp_path / "contract", MASTER_A))
    store = SqlCipherStore(tmp_path / "timeout", MASTER_A)
    with pytest.raises(PortTimeoutError):
        store.list_entries("home-1", "col-1", deadline_s=0.0)


def test_adp1_a_repeat_after_an_edit_is_the_same_request(tmp_path: Path) -> None:
    data_dir = tmp_path / "repeat"
    store = SqlCipherStore(data_dir, MASTER_A)
    first = AppendRequest("c1", "milk", dedupe=False, receipt_id="r-m1", now_s=10.0)
    made = store.append_entry("home-1", first, deadline_s=2.0)
    edit = EditRequest("c1", made.entry_id, "Milk, 2 litres", now_s=11.0)
    assert store.edit_entry("home-1", edit, deadline_s=2.0)
    edited = AppendRequest("c1", "milk, 2 litres", dedupe=False, receipt_id="r-m1", now_s=12.0)
    for at_work in (store, SqlCipherStore(data_dir, MASTER_A)):
        try:
            again = at_work.append_entry("home-1", first, deadline_s=2.0)
        except ReceiptConflictError:
            pytest.fail("an honest repeat after an edit was refused")
        assert (again.added, again.entry_id) == (False, made.entry_id)
        try:
            at_work.append_entry("home-1", edited, deadline_s=2.0)
        except ReceiptConflictError:
            pass
        else:
            pytest.fail("the same receipt with the edited words was taken as a repeat")
    # Dedupe still compares the words on the list now.
    by_words_now = AppendRequest("c1", "MILK, 2 LITRES", dedupe=True, receipt_id="r-m2", now_s=13.0)
    assert store.append_entry("home-1", by_words_now, deadline_s=2.0).entry_id == made.entry_id
    by_first_words = AppendRequest("c1", "milk", dedupe=True, receipt_id="r-m3", now_s=14.0)
    assert store.append_entry("home-1", by_first_words, deadline_s=2.0).added
    # An undone receipt keeps its first words, and an erased home keeps none.
    assert store.undo_entry("home-1", "r-m3", now_s=15.0, max_age_s=600.0, deadline_s=2.0).undone
    reused = AppendRequest("c1", "bread", dedupe=False, receipt_id="r-m3", now_s=16.0)
    with pytest.raises(ReceiptConflictError):
        store.append_entry("home-1", reused, deadline_s=2.0)
    assert store.erase_home("home-1", deadline_s=2.0)
    assert not store.db_path("home-1").exists()


def test_adp1_a_request_replayed_after_its_undo_adds_nothing_after_a_restart(
    tmp_path: Path,
) -> None:
    store = SqlCipherStore(tmp_path, MASTER_A)
    first = AppendRequest("c1", "milk", dedupe=True, receipt_id="r-1", now_s=10.0)
    assert store.append_entry("home-1", first, deadline_s=2.0).added
    assert store.undo_entry("home-1", "r-1", now_s=11.0, max_age_s=600.0, deadline_s=2.0).undone
    for at_work in (store, SqlCipherStore(tmp_path, MASTER_A)):
        replay = at_work.append_entry("home-1", first, deadline_s=2.0)
        assert (replay.added, replay.entry_id, replay.receipt_id) == (False, "", "r-1")
        assert at_work.list_entries("home-1", "c1", deadline_s=2.0) == []
        again = at_work.undo_entry("home-1", "r-1", now_s=12.0, max_age_s=600.0, deadline_s=2.0)
        assert again.reason == "missing"
    assert store.erase_home("home-1", deadline_s=2.0)


def test_adp2_keys_never_appear_in_error_or_disk_files(tmp_path: Path) -> None:
    store_a = SqlCipherStore(tmp_path, MASTER_A)
    req = AppendRequest("col-1", PLANTED_WORD, dedupe=False, receipt_id="r1", now_s=10.0)
    store_a.append_entry("home-1", req, deadline_s=2.0)

    # Planted plaintext and master key must not appear in any file on disk.
    for path in tmp_path.rglob("*"):
        if path.is_file():
            raw = path.read_bytes()
            assert PLANTED_WORD.encode() not in raw
            assert MASTER_A.encode() not in raw

    # Opening home-1's file with another key fails cleanly without leaking any key.
    store_b = SqlCipherStore(tmp_path, MASTER_B)
    with pytest.raises(StorageCorruptError) as exc_info:
        store_b.list_entries("home-1", "col-1", deadline_s=2.0)
    assert MASTER_A not in str(exc_info.value)
    assert MASTER_B not in str(exc_info.value)

    # Copying home-1's file into home-2's path fails because each home has its own key.
    shutil.copy2(store_a.db_path("home-1"), store_a.db_path("home-2"))
    with pytest.raises(StorageCorruptError):
        store_a.list_entries("home-2", "col-1", deadline_s=2.0)

    assert store_a.erase_home("home-1", deadline_s=2.0)
    assert not store_a.erase_home("home-1", deadline_s=2.0)


def test_adp3_sqlcipher3_is_imported_only_in_its_adapter() -> None:
    root = Path(__file__).resolve().parent.parent.parent
    importers: list[str] = []
    for path in root.rglob("*.py"):
        rel = path.relative_to(root).as_posix()
        if rel.startswith((".venv/", "mutants/")):
            continue
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            is_imp = isinstance(node, ast.Import) and any(
                n.name == "sqlcipher3" for n in node.names
            )
            is_from = isinstance(node, ast.ImportFrom) and node.module == "sqlcipher3"
            if is_imp or is_from:
                importers.append(rel)
    assert importers == ["harness/adapters/sqlcipher/store.py"]


def test_adp1_sqlcipher_hardening_nukta_permissions_and_tombstone(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="master_key"):
        SqlCipherStore(tmp_path / "short", "")
    with pytest.raises(ValueError, match="master_key"):
        SqlCipherStore(tmp_path / "short", "too-short")

    data_dir = tmp_path / "secure"
    store = SqlCipherStore(data_dir, MASTER_A)
    assert stat.S_IMODE(data_dir.stat().st_mode) & 0o077 == 0

    # Reading or touching an unknown home must NOT create a database file.
    assert not store.is_home_erased("ghost-home", deadline_s=2.0)
    assert store.list_entries("ghost-home", "c1", deadline_s=2.0) == []
    assert store.get_kv("ghost-home", "ns", "k", deadline_s=2.0) is None
    assert not store.delete_kv("ghost-home", "ns", "k", deadline_s=2.0)
    assert not store.edit_entry("ghost-home", EditRequest("c1", "e1", "x", 10.0), deadline_s=2.0)
    assert not store.undo_request(
        "ghost-home", UndoRequest("r1", 10.0, 600.0), deadline_s=2.0
    ).undone
    assert store.read_events("ghost-home", deadline_s=2.0) == []
    assert not store.db_path("ghost-home").exists()

    # Hindi nukta NFC deduplication (R4) and owner-only file permissions.
    r1 = store.append_entry(
        "home-1",
        AppendRequest("c1", "\u0958", dedupe=True, receipt_id="n1", now_s=10.0),
        deadline_s=2.0,
    )
    r2 = store.append_entry(
        "home-1",
        AppendRequest("c1", "\u0915\u093c", dedupe=True, receipt_id="n2", now_s=11.0),
        deadline_s=2.0,
    )
    assert r1.added
    assert not r2.added
    assert stat.S_IMODE(store.db_path("home-1").stat().st_mode) & 0o077 == 0

    # Derived home key must never leak in error text (ADP-2).
    backup_bytes = store.db_path("home-1").read_bytes()
    home_key_a = hmac.new(MASTER_A.encode(), b"home-1", hashlib.sha256).hexdigest()
    home_key_b = hmac.new(MASTER_B.encode(), b"home-1", hashlib.sha256).hexdigest()
    with pytest.raises(StorageCorruptError) as exc_info:
        SqlCipherStore(data_dir, MASTER_B).list_entries("home-1", "c1", deadline_s=2.0)
    assert home_key_a not in str(exc_info.value)
    assert home_key_b not in str(exc_info.value)

    # Erase deletes the file and the mark survives a restart and a single home file put back
    # from a backup (REC-4). Restoring a backup of the whole data folder comes with restore.
    assert store.erase_home("home-1", deadline_s=2.0)
    assert not store.db_path("home-1").exists()
    store.db_path("home-1").write_bytes(backup_bytes)
    restarted = SqlCipherStore(data_dir, MASTER_A)
    assert restarted.is_home_erased("home-1", deadline_s=2.0)
    assert not restarted.is_home_erased("home-2", deadline_s=2.0)


def test_adp1_sqlcipher_maps_full_and_busy_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = SqlCipherStore(tmp_path / "errors", MASTER_A)
    real_connect = store_mod.sqlcipher3.connect

    def _connect_failing(msg: str) -> object:
        def _opener(database: str, *, timeout: float = 5.0) -> object:
            inner = real_connect(database, timeout=timeout)

            class FaultConn:
                def __getattr__(self, name: str) -> object:
                    return getattr(inner, name)

                def execute(self, sql: str, params: tuple[object, ...] = ()) -> object:
                    if sql.startswith("INSERT INTO entries"):
                        raise store_mod.sqlcipher3.OperationalError(msg)
                    return inner.execute(sql, params)

            return FaultConn()

        return _opener

    monkeypatch.setattr(
        store_mod.sqlcipher3, "connect", _connect_failing("database or disk is full")
    )
    with pytest.raises(StorageFullError):
        store.append_entry(
            "home-1",
            AppendRequest("c1", "overflow", dedupe=False, receipt_id="n3", now_s=12.0),
            deadline_s=2.0,
        )

    monkeypatch.setattr(store_mod.sqlcipher3, "connect", _connect_failing("database is locked"))
    with pytest.raises(PortTimeoutError):
        store.append_entry(
            "home-1",
            AppendRequest("c1", "busy", dedupe=False, receipt_id="n4", now_s=13.0),
            deadline_s=2.0,
        )

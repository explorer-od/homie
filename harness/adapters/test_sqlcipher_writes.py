"""Real SQLCipher store: concurrent writes, erase races, file faults (ADP-1, REC-2, REC-4)."""

import hashlib
import hmac
import os
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from harness.adapters.sqlcipher import store as store_mod
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.ports import storage as storage_mod
from harness.ports.errors import HomeErasedError, PortError, PortTimeoutError, StorageError
from harness.ports.storage import AppendRequest, EditRequest, UndoRequest

MASTER_A = "test-master-secret-alpha-0001"
AT_ONCE = 8
ROUNDS = 10
EDIT_UNDO_ROUNDS = 20
NEW_HOME_ROUNDS = 60
ON_TIME_S = 5.0
SHORT_WAIT_S = 0.2


def _at_once(count: int, work: Callable[[int], object]) -> tuple[list[object], list[str]]:
    """Run work(0..count-1) on threads released together; return results and error names."""
    ready = threading.Barrier(count)

    def run(index: int) -> object:
        ready.wait()
        return work(index)

    with ThreadPoolExecutor(max_workers=count) as pool:
        futures = [pool.submit(run, i) for i in range(count)]
    results: list[object] = []
    errors: list[str] = []
    for future in futures:
        error = future.exception()
        if error is None:
            results.append(future.result())
        else:
            errors.append(type(error).__name__)
    return results, errors


def _values(store: SqlCipherStore, home_id: str = "home-1") -> list[str]:
    return [e.value for e in store.list_entries(home_id, "c1", deadline_s=ON_TIME_S)]


def _add(store: SqlCipherStore, value: str, receipt: str, *, dedupe: bool = False) -> object:
    request = AppendRequest("c1", value, dedupe=dedupe, receipt_id=receipt, now_s=10.0)
    return store.append_entry("home-1", request, deadline_s=ON_TIME_S)


def _dedupe_milk_at_once(store: SqlCipherStore) -> list[str]:
    _, errors = _at_once(AT_ONCE, lambda i: _add(store, "milk", f"r-{i}", dedupe=True))
    return errors


def test_adp1_concurrent_dedupe_adds_of_one_value_save_one_entry(tmp_path: Path) -> None:
    for round_no in range(ROUNDS):
        store = SqlCipherStore(tmp_path / str(round_no), MASTER_A)
        _add(store, "first", "r0")
        errors = _dedupe_milk_at_once(store)
        assert (errors, _values(store)) == ([], ["first", "milk"]), f"round {round_no}"


def _repeat_one_request_at_once(store: SqlCipherStore) -> list[str]:
    _, errors = _at_once(AT_ONCE, lambda _i: _add(store, "milk", "same"))
    return errors


def test_adp1_one_request_repeated_at_once_is_one_entry_and_no_error(tmp_path: Path) -> None:
    for round_no in range(ROUNDS):
        store = SqlCipherStore(tmp_path / str(round_no), MASTER_A)
        _add(store, "first", "r0")
        errors = _repeat_one_request_at_once(store)
        assert (errors, _values(store)) == ([], ["first", "milk"]), f"round {round_no}"


def _edit_and_undo_at_once(store: SqlCipherStore, entry_id: str) -> tuple[list[str], bool, bool]:
    done: dict[int, bool] = {}

    def work(index: int) -> None:
        if index:
            undo = UndoRequest("r1", now_s=11.0, max_age_s=600.0)
            done[index] = store.undo_request("home-1", undo, deadline_s=ON_TIME_S).undone
        else:
            edit = EditRequest("c1", entry_id, "soap", now_s=11.0)
            done[index] = store.edit_entry("home-1", edit, deadline_s=ON_TIME_S)

    _, errors = _at_once(2, work)
    return errors, done.get(0, False), done.get(1, False)


def test_adp1_concurrent_edit_and_undo_never_both_succeed(tmp_path: Path) -> None:
    for round_no in range(EDIT_UNDO_ROUNDS):
        store = SqlCipherStore(tmp_path / str(round_no), MASTER_A)
        made = store.append_entry(
            "home-1",
            AppendRequest("c1", "milk", dedupe=False, receipt_id="r1", now_s=10.0),
            deadline_s=ON_TIME_S,
        )
        errors, edited, undone = _edit_and_undo_at_once(store, made.entry_id)
        assert errors == [], f"round {round_no}"
        assert not (edited and undone), f"round {round_no}: edit and undo both succeeded"
        assert _values(store) == ([] if undone else ["soap" if edited else "milk"])


def _first_saves_at_once(store: SqlCipherStore, writers: int) -> list[str]:
    _, errors = _at_once(writers, lambda i: _add(store, f"item-{i}", f"r-{i}"))
    return errors


def test_adp1_a_new_homes_first_saves_at_once_all_succeed(tmp_path: Path) -> None:
    # Pairs of first saves meet the race most often; rounds of eight check the wider case.
    for round_no in range(NEW_HOME_ROUNDS):
        writers = AT_ONCE if round_no % 2 else 2
        store = SqlCipherStore(tmp_path / str(round_no), MASTER_A)
        errors = _first_saves_at_once(store, writers)
        assert errors == [], f"round {round_no}"
        assert sorted(_values(store)) == sorted(f"item-{i}" for i in range(writers))


def test_adp1_a_permission_failure_does_not_report_a_committed_save_as_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = SqlCipherStore(tmp_path, MASTER_A)
    _add(store, "first", "r0")
    real_chmod = os.chmod

    def failing_chmod(
        path: str | os.PathLike[str] | int,
        mode: int,
        *,
        dir_fd: int | None = None,
        follow_symlinks: bool = True,
    ) -> None:
        if str(path).endswith(".db"):
            raise PermissionError("chmod refused")
        real_chmod(path, mode, dir_fd=dir_fd, follow_symlinks=follow_symlinks)

    with monkeypatch.context() as patch:
        patch.setattr(os, "chmod", failing_chmod)
        try:
            _add(store, "second", "r1")
        except PortError:
            reported_saved = False
        else:
            reported_saved = True
    assert ("second" in _values(store)) == reported_saved


def _assert_erased(store: SqlCipherStore) -> None:
    assert store.is_home_erased("home-1", deadline_s=ON_TIME_S)
    assert _values(store) == []
    assert store.get_kv("home-1", "ns", "k", deadline_s=ON_TIME_S) is None
    assert store.read_events("home-1", deadline_s=ON_TIME_S) == []
    with pytest.raises(HomeErasedError):
        _add(store, "late", "r-late")
    with pytest.raises(HomeErasedError):
        store.put_kv("home-1", "ns", "k", "late", deadline_s=ON_TIME_S)


def test_rec4_a_failed_erase_mark_deletes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = SqlCipherStore(tmp_path, MASTER_A)
    _add(store, "milk", "r0")

    def failing_fsync(fd: int) -> None:
        raise OSError(f"disk refused to flush {fd}")

    with monkeypatch.context() as patch:
        patch.setattr(os, "fsync", failing_fsync)
        with pytest.raises(StorageError):
            store.erase_home("home-1", deadline_s=ON_TIME_S)
    assert not store.is_home_erased("home-1", deadline_s=ON_TIME_S)
    assert _values(store) == ["milk"]


def test_rec4_a_home_file_put_back_after_erase_is_not_readable_and_takes_no_writes(
    tmp_path: Path,
) -> None:
    store = SqlCipherStore(tmp_path, MASTER_A)
    _add(store, "milk", "r0")
    store.put_kv("home-1", "ns", "k", "v", deadline_s=ON_TIME_S)
    store.log_event("home-1", "write", "ok", now_s=10.0, deadline_s=ON_TIME_S)
    backup = store.db_path("home-1").read_bytes()
    assert store.erase_home("home-1", deadline_s=ON_TIME_S)
    store.db_path("home-1").write_bytes(backup)
    _assert_erased(SqlCipherStore(tmp_path, MASTER_A))


def test_rec4_a_damaged_home_file_is_still_erased(tmp_path: Path) -> None:
    store = SqlCipherStore(tmp_path, MASTER_A)
    _add(store, "milk", "r0")
    store.db_path("home-1").write_bytes(b"damaged" * 1000)
    assert store.erase_home("home-1", deadline_s=ON_TIME_S)
    assert not store.db_path("home-1").exists()
    _assert_erased(store)


def test_rec4_an_erase_that_cannot_get_the_writer_lock_keeps_the_mark(tmp_path: Path) -> None:
    store = SqlCipherStore(tmp_path, MASTER_A)
    _add(store, "milk", "r0")
    home_key = hmac.new(MASTER_A.encode(), b"home-1", hashlib.sha256).hexdigest()
    writer = store_mod.sqlcipher3.connect(str(store.db_path("home-1")), isolation_level=None)
    try:
        writer.execute(f"PRAGMA key = \"x'{home_key}'\"")
        writer.execute("BEGIN IMMEDIATE")
        with pytest.raises(PortTimeoutError):
            store.erase_home("home-1", deadline_s=SHORT_WAIT_S)
    finally:
        writer.close()
    assert store.db_path("home-1").exists()
    _assert_erased(store)
    assert store.erase_home("home-1", deadline_s=ON_TIME_S)
    assert not store.db_path("home-1").exists()


def test_rec4_a_save_under_way_when_erase_starts_is_refused_and_leaves_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = SqlCipherStore(tmp_path, MASTER_A)
    _add(store, "milk", "r0")
    real_connect = store_mod.sqlcipher3.connect
    erased: dict[str, bool] = {}

    def connect_after_erase(database: str, *, timeout: float = 5.0, uri: bool = False) -> object:
        if not erased:
            erased["started"] = True
            erased["existed"] = store.erase_home("home-1", deadline_s=ON_TIME_S)
        return real_connect(database, timeout=timeout, uri=uri)

    monkeypatch.setattr(store_mod.sqlcipher3, "connect", connect_after_erase)
    with pytest.raises(HomeErasedError):
        _add(store, "soap", "r1")
    assert erased == {"started": True, "existed": True}
    for suffix in ("", "-wal", "-shm"):
        assert not Path(f"{store.db_path('home-1')}{suffix}").exists()
    _assert_erased(store)


def _erase_while_writing(store: SqlCipherStore) -> list[str]:
    def work(index: int) -> object:
        if index == 0:
            return store.erase_home("home-1", deadline_s=ON_TIME_S)
        return _add(store, f"item-{index}", f"r-{index}")

    _, errors = _at_once(AT_ONCE, work)
    return errors


def test_rec4_writes_racing_an_erase_leave_no_data_file(tmp_path: Path) -> None:
    for round_no in range(ROUNDS):
        store = SqlCipherStore(tmp_path / str(round_no), MASTER_A)
        _add(store, "milk", "r0")

        errors = _erase_while_writing(store)
        assert set(errors) <= {"HomeErasedError"}, f"round {round_no}: {errors}"
        for suffix in ("", "-wal", "-shm"):
            path = Path(f"{store.db_path('home-1')}{suffix}")
            assert not path.exists(), f"round {round_no}: {path.name} left behind"
        _assert_erased(store)


def test_adp1_delete_entry_enforces_revision_across_restart(tmp_path: Path) -> None:
    """018 R2: delete_entry checks expected_revision and removes matching rows durably."""
    store1 = SqlCipherStore(tmp_path, MASTER_A)
    missing = storage_mod.DeleteRequest(
        "c1", "no-such", now_s=10.0, audit_event=("collection.remove", "s")
    )
    assert store1.delete_entry("home-1", missing, deadline_s=ON_TIME_S) is False

    made = store1.append_entry(
        "home-1",
        AppendRequest("c1", "milk", dedupe=False, receipt_id="r1", now_s=10.0),
        deadline_s=ON_TIME_S,
    )
    # Concurrent edit bumps revision 1 -> 2; stale expected_revision=1 must not mutate.
    assert store1.edit_entry(
        "home-1", EditRequest("c1", made.entry_id, "2L milk", now_s=11.0), deadline_s=ON_TIME_S
    )
    stale_edit = storage_mod.EditRequest(
        "c1", made.entry_id, "stale milk", now_s=11.5, expected_revision=1
    )
    assert store1.edit_entry("home-1", stale_edit, deadline_s=ON_TIME_S) is False
    stale = storage_mod.DeleteRequest(
        "c1", made.entry_id, now_s=12.0, audit_event=("collection.remove", "s"), expected_revision=1
    )
    assert store1.delete_entry("home-1", stale, deadline_s=ON_TIME_S) is False
    assert _values(store1) == ["2L milk"]

    # Matching revision=2 deletes durably; second delete returns False.
    fresh = storage_mod.DeleteRequest(
        "c1", made.entry_id, now_s=13.0, audit_event=("collection.remove", "s"), expected_revision=2
    )
    assert store1.delete_entry("home-1", fresh, deadline_s=ON_TIME_S) is True
    assert store1.delete_entry("home-1", fresh, deadline_s=ON_TIME_S) is False
    uncond = store1.append_entry(
        "home-1",
        AppendRequest("c1", "butter", dedupe=False, receipt_id="r1b", now_s=13.5),
        deadline_s=ON_TIME_S,
    )
    uncond_req = storage_mod.DeleteRequest("c1", uncond.entry_id, now_s=13.6)
    assert store1.delete_entry("home-1", uncond_req, deadline_s=ON_TIME_S) is True
    assert _values(SqlCipherStore(tmp_path, MASTER_A)) == []


def test_adp1_clear_collection_is_atomic_across_restart(tmp_path: Path) -> None:
    """018 R2: clear_collection removes all entries in one collection atomically across restart."""
    store1 = SqlCipherStore(tmp_path, MASTER_A)
    req = storage_mod.ClearRequest("c1", now_s=10.0, audit_event=("collection.clear", "s"))
    assert store1.clear_collection("home-1", req, deadline_s=ON_TIME_S) == 0
    store1.append_entry(
        "home-1",
        AppendRequest("c1", "eggs", dedupe=False, receipt_id="r2", now_s=14.0),
        deadline_s=ON_TIME_S,
    )
    store1.append_entry(
        "home-1",
        AppendRequest("c1", "bread", dedupe=False, receipt_id="r3", now_s=14.0),
        deadline_s=ON_TIME_S,
    )
    store1.append_entry(
        "home-1",
        AppendRequest("c2", "notes", dedupe=False, receipt_id="r4", now_s=14.0),
        deadline_s=ON_TIME_S,
    )
    two = 2
    assert store1.clear_collection("home-1", req, deadline_s=ON_TIME_S) == two
    assert store1.clear_collection("home-1", req, deadline_s=ON_TIME_S) == 0
    store2 = SqlCipherStore(tmp_path, MASTER_A)
    assert _values(store2) == []
    assert [e.value for e in store2.list_entries("home-1", "c2", deadline_s=ON_TIME_S)] == ["notes"]

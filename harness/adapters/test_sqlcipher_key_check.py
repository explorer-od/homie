"""Real SQLCipher store: proving the main key against home files already there (ADP-1, ADP-2).

A start that finds no key mark asks the store to open the files of the homes it knows,
read-only. The check must never create, change or leave behind a file, whatever the key.
"""

import hashlib
from pathlib import Path

import pytest

from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.ports.errors import StorageCorruptError

KEY_A = "first-invented-main-key-0123"
KEY_B = "other-invented-main-key-4567"
ON_TIME_S = 5.0


def _snapshot(data_dir: Path) -> list[tuple[str, int, int, str]]:
    """Every path under the folder with its mode, size and content hash."""
    paths = [data_dir, *sorted(data_dir.rglob("*"))]
    return [
        (
            str(p.relative_to(data_dir)),
            p.stat().st_mode,
            p.stat().st_size if p.is_file() else 0,
            hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else "",
        )
        for p in paths
    ]


def _folder_with_two_homes(data_dir: Path) -> None:
    store = SqlCipherStore(data_dir, KEY_A)
    store.put_kv("home-a", "items", "shampoo", "installed", deadline_s=ON_TIME_S)
    store.put_kv("home-b", "items", "soap", "installed", deadline_s=ON_TIME_S)


def test_adp1_check_key_refuses_a_key_that_does_not_open_a_known_home_and_changes_nothing(
    tmp_path: Path,
) -> None:
    _folder_with_two_homes(tmp_path)
    before = _snapshot(tmp_path)
    with pytest.raises(StorageCorruptError) as refused:
        SqlCipherStore(tmp_path, KEY_B).check_key(["home-c", "home-b"], deadline_s=ON_TIME_S)
    assert KEY_B not in str(refused.value)
    assert _snapshot(tmp_path) == before


def test_adp1_check_key_proves_the_right_key_read_only_and_leaves_no_file(
    tmp_path: Path,
) -> None:
    _folder_with_two_homes(tmp_path)
    before = _snapshot(tmp_path)
    store = SqlCipherStore(tmp_path, KEY_A)
    assert store.check_key(["home-c", "home-a"], deadline_s=ON_TIME_S) is True
    assert _snapshot(tmp_path) == before
    # Homes it was not told about cannot be opened, so the key is not proved by them.
    assert store.check_key(["home-c"], deadline_s=ON_TIME_S) is False
    assert SqlCipherStore(tmp_path, KEY_B).check_key([], deadline_s=ON_TIME_S) is False
    assert _snapshot(tmp_path) == before


def test_adp1_check_key_passes_a_folder_that_holds_no_home_data(tmp_path: Path) -> None:
    store = SqlCipherStore(tmp_path, KEY_A)
    store.put_kv("home-gone", "items", "soap", "installed", deadline_s=ON_TIME_S)
    store.erase_home("home-gone", deadline_s=ON_TIME_S)
    # An erased home's file left by a stop between its mark and its deletion, an empty file
    # and a draft are no home data, under any key.
    (tmp_path / store.db_path("home-gone").name).write_bytes(b"left over" * 100)
    store.db_path("home-empty").touch()
    (tmp_path / f".{store.db_path('home-draft').name}.0123abcd").write_bytes(b"draft")
    before = _snapshot(tmp_path)
    other = SqlCipherStore(tmp_path, KEY_B)
    assert other.check_key(["home-gone", "home-empty"], deadline_s=ON_TIME_S) is True
    assert _snapshot(tmp_path) == before

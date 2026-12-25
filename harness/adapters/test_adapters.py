"""Tests for harness/adapters (ADP-1, ADP-2, ADP-3, REC-6 on real SQLCipher)."""

import ast
import shutil
from pathlib import Path

import pytest

from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.ports.contract_tests import run_store_contract_tests
from harness.ports.errors import PortTimeoutError, StorageCorruptError
from harness.ports.storage import AppendRequest

MASTER_A = "test-master-secret-alpha-0001"
MASTER_B = "test-master-secret-beta-0002"
PLANTED_WORD = "PLANTED_PRIVATE_TOKEN_7741"


def test_adp1_sqlcipher_adapter_passes_shared_store_contract_tests(tmp_path: Path) -> None:
    run_store_contract_tests(lambda: SqlCipherStore(tmp_path / "contract", MASTER_A))
    store = SqlCipherStore(tmp_path / "timeout", MASTER_A)
    with pytest.raises(PortTimeoutError):
        store.list_entries("home-1", "col-1", deadline_s=0.0)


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

    assert store_a.erase_home("home-1")
    assert not store_a.erase_home("home-1")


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

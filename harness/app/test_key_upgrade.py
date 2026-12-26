"""APP-1: a start over a folder an earlier version wrote, with no key mark, proves the key first.

Earlier versions wrote no key mark, and an owner command could store a home's data before
any pairing. A missing mark therefore does not mean an empty folder: a key that does not
open the data already there is refused and the folder is left exactly as it was.
"""

import hashlib
import hmac
from pathlib import Path

import pytest
from aiohttp import web

from harness.adapters.sqlcipher import store as store_mod
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.app import runtime as runtime_mod
from harness.app.runtime import KEY_MARK, KEY_MARK_NAMESPACE, HomieRuntime
from harness.app.settings import ConfigError, load_settings
from harness.front_door.door import SYSTEM_HOME

KEY_A = "first-invented-main-key-0123"
KEY_B = "other-invented-main-key-4567"
ON_TIME_S = 5.0

# The first version's shared erase list, copied by hand from that version.
OLD_ERASE_LIST = "_tombstones.db"
OLD_ERASE_LIST_SCOPE = "__homie_tombstones__"


def _env(data_dir: Path, key: str, home: str = "") -> dict[str, str]:
    env = {"HOMIE_DATA_DIR": str(data_dir), "HOMIE_MASTER_KEY": key}
    if home:
        env["HOMIE_BOOTSTRAP_HOME"] = home
    return env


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


def _earlier_version_home(data_dir: Path, *homes: str) -> SqlCipherStore:
    """Store an item in each home the way an earlier owner command did: no key mark."""
    store = SqlCipherStore(data_dir, KEY_A)
    for home in homes:
        store.put_kv(home, "items", "shampoo", "installed", deadline_s=ON_TIME_S)
    return store


def _write_old_erase_list(data_dir: Path, erased_home: str) -> None:
    key_hex = hmac.new(KEY_A.encode(), OLD_ERASE_LIST_SCOPE.encode(), hashlib.sha256).hexdigest()
    conn = store_mod.sqlcipher3.connect(str(data_dir / OLD_ERASE_LIST), isolation_level=None)
    try:
        conn.execute(f"PRAGMA key = \"x'{key_hex}'\"")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("CREATE TABLE tombstones (home_hash TEXT PRIMARY KEY)")
        home_hash = hashlib.sha256(erased_home.encode()).hexdigest()
        conn.execute("INSERT INTO tombstones (home_hash) VALUES (?)", (home_hash,))
    finally:
        conn.close()


def _refused(data_dir: Path, argv: list[str], env: dict[str, str], served: list[str]) -> str:
    """Start the program, expect a refusal that leaves the folder as it was, return its words."""
    before = _snapshot(data_dir)

    def serve(_app: web.Application, *, host: str, port: int) -> None:
        served.append(f"{host}:{port}")

    with pytest.raises(ConfigError) as refused:
        runtime_mod.run_cli(argv, env, serve=serve)
    assert _snapshot(data_dir) == before
    message = str(refused.value)
    assert "HOMIE_MASTER_KEY" in message
    assert KEY_A not in message
    assert KEY_B not in message
    return message


def _started(argv: list[str], env: dict[str, str], served: list[str]) -> None:
    def serve(_app: web.Application, *, host: str, port: int) -> None:
        served.append(f"{host}:{port}")

    runtime_mod.run_cli(argv, env, serve=serve)


def test_app1_wrong_key_over_an_unpaired_earlier_folder_changes_nothing_and_the_right_key_starts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "data"
    _earlier_version_home(data_dir, "home-a")
    served: list[str] = []

    # Another key is refused before it issues a code, serves or writes anything.
    _refused(data_dir, ["--issue-code", "home-a"], _env(data_dir, KEY_B), served)
    out, err = capsys.readouterr()
    assert "PAIRING_CODE" not in out
    assert KEY_B not in out + err
    assert served == []

    # The original key still starts, issues a code and now writes the key mark.
    _started(["--issue-code", "home-a"], _env(data_dir, KEY_A), served)
    assert "PAIRING_CODE home=home-a code=PAIR-" in capsys.readouterr().out
    assert len(served) == 1
    reopened = SqlCipherStore(data_dir, KEY_A)
    assert reopened.get_kv(SYSTEM_HOME, KEY_MARK_NAMESPACE, KEY_MARK, deadline_s=ON_TIME_S)
    assert reopened.get_kv("home-a", "items", "shampoo", deadline_s=ON_TIME_S) == "installed"

    # From now on the mark refuses the other key, whichever home it names.
    _refused(data_dir, ["--issue-code", "home-z"], _env(data_dir, KEY_B), served)
    assert "PAIRING_CODE" not in capsys.readouterr().out
    assert len(served) == 1


def test_app1_an_earlier_folder_whose_homes_are_not_named_is_refused_until_one_is(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "data"
    _earlier_version_home(data_dir, "home-a", "home-b")
    served: list[str] = []

    # A key that names only a new home cannot be proved by any file there, so it is refused.
    message = _refused(data_dir, ["--issue-code", "home-new"], _env(data_dir, KEY_B), served)
    assert "HOMIE_BOOTSTRAP_HOME" in message
    assert "PAIRING_CODE" not in capsys.readouterr().out
    # Building the runtime with no home named, as owner commands do, is refused the same way.
    before = _snapshot(data_dir)
    with pytest.raises(ConfigError, match="HOMIE_BOOTSTRAP_HOME"):
        HomieRuntime(load_settings(_env(data_dir, KEY_A)))
    assert _snapshot(data_dir) == before
    assert served == []

    # Naming one of its homes proves the original key for the whole folder.
    _started([], _env(data_dir, KEY_A, home="home-b"), served)
    assert "PAIRING_CODE home=home-b code=PAIR-" in capsys.readouterr().out
    assert len(served) == 1
    again = HomieRuntime(load_settings(_env(data_dir, KEY_A)))
    assert again.records.get_kv("home-a", "items", "shampoo") == "installed"
    assert again.records.get_kv("home-b", "items", "shampoo") == "installed"


def test_app1_wrong_key_over_a_first_version_folder_with_an_erase_list_changes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "data"
    _earlier_version_home(data_dir, "home-a")
    _write_old_erase_list(data_dir, "home-gone")
    served: list[str] = []

    _refused(data_dir, ["--issue-code", "home-a"], _env(data_dir, KEY_B), served)
    assert "PAIRING_CODE" not in capsys.readouterr().out
    assert served == []

    # The original key carries the erase list over and starts.
    _started(["--issue-code", "home-a"], _env(data_dir, KEY_A), served)
    assert "PAIRING_CODE home=home-a code=PAIR-" in capsys.readouterr().out
    assert len(served) == 1
    reopened = HomieRuntime(load_settings(_env(data_dir, KEY_A)))
    assert reopened.records.is_erased("home-gone")
    assert not (data_dir / OLD_ERASE_LIST).exists()
    assert reopened.records.get_kv("home-a", "items", "shampoo") == "installed"

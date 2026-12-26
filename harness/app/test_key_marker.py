"""APP-1: the main key is checked against a key mark written on the first start."""

from pathlib import Path

import pytest
from aiohttp import web

from harness.app import runtime as runtime_mod
from harness.app.runtime import KEY_MARK, KEY_MARK_NAMESPACE, HomieRuntime
from harness.app.settings import ConfigError, load_settings
from harness.front_door.door import SYSTEM_HOME

KEY_A = "first-invented-main-key-0123"
KEY_B = "other-invented-main-key-4567"


def _env(data_dir: Path, key: str) -> dict[str, str]:
    return {"HOMIE_DATA_DIR": str(data_dir), "HOMIE_MASTER_KEY": key}


def test_app1_first_start_on_empty_folder_writes_the_key_mark(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    runtime = HomieRuntime(load_settings(_env(data_dir, KEY_A)))
    assert runtime.records.get_kv(SYSTEM_HOME, KEY_MARK_NAMESPACE, KEY_MARK) is not None
    # A second start with the same key reads the same mark and keeps it.
    again = HomieRuntime(load_settings(_env(data_dir, KEY_A)))
    assert again.records.get_kv(SYSTEM_HOME, KEY_MARK_NAMESPACE, KEY_MARK) is not None


def test_app1_wrong_key_before_first_pair_stops_start_and_names_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "data"
    served: list[str] = []

    def serve(_app: web.Application, *, host: str, port: int) -> None:
        served.append(f"{host}:{port}")

    # First start with key A; an owner stores an item in a home before any patch pairs.
    first = HomieRuntime(load_settings(_env(data_dir, KEY_A)))
    first.records.put_kv("home-a", "items", "shampoo", "installed")
    first.stop()

    # Another key is refused by the program's start before serving or issuing a code.
    with pytest.raises(ConfigError) as exc_info:
        runtime_mod.run_cli(["--issue-code", "home-a"], _env(data_dir, KEY_B), serve=serve)
    message = str(exc_info.value)
    assert "HOMIE_MASTER_KEY" in message
    assert KEY_B not in message
    assert KEY_A not in message
    out, err = capsys.readouterr()
    assert "PAIRING_CODE" not in out
    assert KEY_B not in out + err
    assert served == []

    # Building the runtime directly with the other key, as owner commands do, is refused too.
    with pytest.raises(ConfigError, match="HOMIE_MASTER_KEY"):
        HomieRuntime(load_settings(_env(data_dir, KEY_B)))

    # The right key still starts over that data, issues a code and finds the item.
    runtime_mod.run_cli(["--issue-code", "home-a"], _env(data_dir, KEY_A), serve=serve)
    assert "PAIRING_CODE home=home-a code=PAIR-" in capsys.readouterr().out
    assert len(served) == 1
    reopened = HomieRuntime(load_settings(_env(data_dir, KEY_A)))
    assert reopened.records.get_kv("home-a", "items", "shampoo") == "installed"

"""Secret files, the settings file and a start that gives a working home (APP-1, REG-1)."""

import json
import stat
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.keys import create_key_file, read_key_file
from harness.app.owner import switch_on
from harness.app.runtime import HomieRuntime, run_cli
from harness.app.settings import ConfigError, load_settings

ITEM = Path(__file__).resolve().parents[2] / "items" / "skills" / "lists" / "item.json"
KEY = "k7Qm2Xv9Lp4Rt8Wn3Bz6Hd1Fs5Jc0Ya2Pq"
OTHER = "p3Nf8Gk1Vw6Sx2Cm9Tq4Zr7Ub5Ej0Ld4Mt"
OWNER_ONLY = 0o600
# One start asks for four codes and the next for one.
FIRST_CODES, STARTS = 4, 2


def _key_file(folder: Path, text: str = KEY, mode: int = 0o600) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "master_key"
    path.write_text(text + "\n", encoding="utf-8")
    path.chmod(mode)
    return path


def _keep(into: list[Any]) -> Callable[..., None]:
    """Stand in for the web server: keep what it was given."""

    def serve(app: object, **_options: object) -> None:
        into.append(app)

    return serve


def test_app1_the_key_is_read_from_a_file(tmp_path: Path) -> None:
    path = _key_file(tmp_path / "secrets")
    env = {"HOMIE_DATA_DIR": str(tmp_path / "data"), "HOMIE_MASTER_KEY_FILE": str(path)}

    assert load_settings(env).master_key == KEY


@pytest.mark.parametrize(
    ("text", "mode", "reason"),
    [
        (KEY, 0o644, "readable by others"),
        (KEY, 0o640, "readable by others"),
        ("short", 0o600, "too weak"),
        ("a" * 40, 0o600, "too weak"),
        ("change-me-change-me-change-me-change", 0o600, "example"),
        ("secret-key-for-tests-secret-key-for-tests", 0o600, "example"),
    ],
)
def test_app1_an_unsafe_key_file_is_refused(
    tmp_path: Path, text: str, mode: int, reason: str
) -> None:
    path = _key_file(tmp_path / "secrets", text, mode)

    with pytest.raises(ConfigError, match=reason) as refused:
        read_key_file(path, tmp_path / "data")

    assert "HOMIE_MASTER_KEY_FILE" in str(refused.value)
    assert text not in str(refused.value)


def test_app1_a_missing_key_file_and_one_inside_the_data_folder_are_refused(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="not found"):
        read_key_file(tmp_path / "nowhere", tmp_path / "data")
    inside = _key_file(tmp_path / "data" / "deeper")
    with pytest.raises(ConfigError, match="inside the data folder"):
        read_key_file(inside, tmp_path / "data")


def test_app1_a_key_given_twice_is_refused(tmp_path: Path) -> None:
    path = _key_file(tmp_path / "secrets")
    env = {
        "HOMIE_DATA_DIR": str(tmp_path / "data"),
        "HOMIE_MASTER_KEY_FILE": str(path),
        "HOMIE_MASTER_KEY": OTHER,
    }

    with pytest.raises(ConfigError, match="only one"):
        load_settings(env)


def test_app1_setup_makes_a_private_key_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "secrets" / "master_key"

    run_cli(["--setup"], {"HOMIE_MASTER_KEY_FILE": str(path)})
    first = path.read_text(encoding="utf-8")
    run_cli(["--setup"], {"HOMIE_MASTER_KEY_FILE": str(path)})

    assert stat.S_IMODE(path.stat().st_mode) == OWNER_ONLY
    assert read_key_file(path, tmp_path / "data") == first.strip()
    assert path.read_text(encoding="utf-8") == first
    said = capsys.readouterr().out
    assert first.strip() not in said
    assert "copy" in said
    assert "already" in said
    assert create_key_file(tmp_path / "second") is True
    assert (tmp_path / "second").read_text(encoding="utf-8") != first


def test_app1_setup_without_a_key_file_setting_is_refused() -> None:
    with pytest.raises(ConfigError, match="HOMIE_MASTER_KEY_FILE"):
        run_cli(["--setup"], {})


def test_app1_a_wrong_key_stops_the_start_before_a_code_is_issued(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = {"HOMIE_DATA_DIR": str(tmp_path), "HOMIE_MASTER_KEY": KEY}
    run_cli(["--issue-code", "home-a"], env, serve=lambda *_a, **_k: None)
    capsys.readouterr()
    served: list[bool] = []

    with pytest.raises(ConfigError, match="does not open"):
        run_cli(
            ["--issue-code", "home-a"],
            {**env, "HOMIE_MASTER_KEY": OTHER},
            serve=lambda *_a, **_k: served.append(True),
        )

    assert served == []
    assert "PAIRING_CODE" not in capsys.readouterr().out


def test_app1_a_wrong_key_on_data_with_no_mark_does_not_lock_the_right_key_out(
    tmp_path: Path,
) -> None:
    env = {"HOMIE_DATA_DIR": str(tmp_path), "HOMIE_MASTER_KEY": KEY}
    door = HomieRuntime(load_settings(env)).front_door
    code = door.issue_code("home-a")
    door.pair(Pair(format="homie.pair/1", code=code, label="p-a", parts=["mic"]), source="test")

    with pytest.raises(ConfigError, match="HOMIE_MASTER_KEY"):
        run_cli([], {**env, "HOMIE_MASTER_KEY": OTHER}, serve=_keep([]))
    apps: list[Any] = []
    run_cli([], env, serve=_keep(apps))

    assert len(apps) == 1


def test_app1_the_environment_wins_over_the_settings_file(tmp_path: Path) -> None:
    config = tmp_path / "homie.toml"
    config.write_text(
        f'port = 9000\nmode = "cloud"\ndata_dir = "{tmp_path / "data"}"\n', encoding="utf-8"
    )
    env = {"HOMIE_CONFIG_FILE": str(config), "HOMIE_MASTER_KEY": KEY, "HOMIE_PORT": "9001"}

    loaded = load_settings(env)

    assert (loaded.port, loaded.mode, loaded.data_dir) == (9001, "cloud", tmp_path / "data")


@pytest.mark.parametrize(
    ("text", "named"),
    [
        ("prot = 1\n", "prot"),
        (f'master_key = "{OTHER}"\n', "master_key"),
        ("port = 70000\n", "HOMIE_PORT"),
    ],
)
def test_app1_a_wrong_settings_file_is_refused(tmp_path: Path, text: str, named: str) -> None:
    config = tmp_path / "homie.toml"
    config.write_text(text, encoding="utf-8")
    env = {
        "HOMIE_CONFIG_FILE": str(config),
        "HOMIE_DATA_DIR": str(tmp_path),
        "HOMIE_MASTER_KEY": KEY,
    }

    with pytest.raises(ConfigError, match=named) as refused:
        load_settings(env)

    assert OTHER not in str(refused.value)


def test_reg1_the_start_command_switches_on_what_the_setting_names(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = {"HOMIE_DATA_DIR": str(tmp_path), "HOMIE_MASTER_KEY": KEY, "HOMIE_SWITCH_ON": str(ITEM)}
    apps: list[Any] = []

    run_cli(["--issue-code", "home-a", "--codes", "4"], env, serve=_keep(apps))
    run_cli(["--issue-code", "home-a"], env, serve=_keep(apps))

    lines = capsys.readouterr().out.splitlines()
    codes = [
        line.split("code=")[1] for line in lines if line.startswith("PAIRING_CODE home=home-a")
    ]
    assert len(set(codes)) == len(codes) == FIRST_CODES + 1
    assert len(apps) == STARTS


@pytest.mark.parametrize("count", ["0", "21"])
def test_app1_a_wrong_number_of_codes_is_refused(tmp_path: Path, count: str) -> None:
    env = {"HOMIE_DATA_DIR": str(tmp_path), "HOMIE_MASTER_KEY": KEY}

    with pytest.raises(ConfigError, match="--codes"):
        run_cli(["--issue-code", "home-a", "--codes", count], env, serve=lambda *_a, **_k: None)


def test_app1_a_missing_settings_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="HOMIE_CONFIG_FILE"):
        load_settings({"HOMIE_CONFIG_FILE": str(tmp_path / "none.toml"), "HOMIE_MASTER_KEY": KEY})


@pytest.mark.parametrize("value", ["/nowhere/item.json", "BROKEN"])
def test_app1_an_item_that_cannot_be_read_stops_the_start(tmp_path: Path, value: str) -> None:
    if value == "BROKEN":
        broken = tmp_path / "item.json"
        broken.write_text(json.dumps({"id": "x"}), encoding="utf-8")
        value = str(broken)
    env = {"HOMIE_DATA_DIR": str(tmp_path), "HOMIE_MASTER_KEY": KEY, "HOMIE_SWITCH_ON": value}

    with pytest.raises(ConfigError, match="HOMIE_SWITCH_ON"):
        run_cli(["--issue-code", "home-a"], env, serve=_keep([]))


def test_app1_something_that_is_not_a_file_is_refused_unread(tmp_path: Path) -> None:
    folder = tmp_path / "secrets" / "master_key"
    folder.mkdir(parents=True, mode=0o700)

    with pytest.raises(ConfigError, match="not found as a file"):
        read_key_file(folder, tmp_path / "data")


def _list_add(runtime: HomieRuntime, caller: Any, request_id: str, language: str, text: str) -> str:
    request = Request(
        format="homie.request/1", request_id=request_id, language=language, text=text, held=True
    )
    return runtime.handle_request(caller, request).status


def _paired(runtime: HomieRuntime, home: str) -> Any:
    code = runtime.front_door.issue_code(home)
    pair = Pair(format="homie.pair/1", code=code, label=f"{home}-patch", parts=["mic", "screen"])
    return runtime.front_door.verify(runtime.front_door.pair(pair, source=home).token, source=home)


def _started(env: dict[str, str]) -> HomieRuntime:
    """One start of two homes, switched on as the start command does it."""
    runtime = HomieRuntime(replace(load_settings(env), named_homes=("home-a", "home-b")))
    for home in ("home-a", "home-b"):
        switch_on(runtime.registry, home, runtime.settings.switch_on)
    return runtime


def test_tst1_two_homes_keep_their_lists_apart_through_a_restart(tmp_path: Path) -> None:
    env = {"HOMIE_DATA_DIR": str(tmp_path), "HOMIE_MASTER_KEY": KEY, "HOMIE_SWITCH_ON": str(ITEM)}
    first = _started(env)
    a, b = _paired(first, "home-a"), _paired(first, "home-b")

    assert _list_add(first, a, "r1", "en", "shampoo is over") == "done"
    assert _list_add(first, b, "r1", "hi-IN", "चाय खत्म हो गई") == "done"
    assert _list_add(first, a, "r2", "mr-IN", "साखर संपली") == "done"

    again = _started(env)
    assert [e.value for e in again.records.read("home-a", "shopping")] == ["shampoo", "साखर"]
    assert [e.value for e in again.records.read("home-b", "shopping")] == ["चाय"]

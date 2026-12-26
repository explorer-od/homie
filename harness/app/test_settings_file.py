"""Settings keep their types, and the environment wins over the file (APP-1)."""

import os
import stat
from pathlib import Path

import pytest

from harness.app.keys import create_key_file, read_key_file
from harness.app.settings import ConfigError, load_settings

KEY = "k7Qm2Xv9Lp4Rt8Wn3Bz6Hd1Fs5Jc0Ya2Pq"
OTHER = "p3Nf8Gk1Vw6Sx2Cm9Tq4Zr7Ub5Ej0Ld4Mt"
SHORT = "k7Qm2Xv9Lp4Rt8Wn3Bz6Hd1Fs5Jc0Ya"
PORT = 9000
PRICE_OUT = 750.5
OWNER_ONLY_FOLDER = 0o700


def _load(folder: Path, text: str, **env: str) -> object:
    config = folder / "homie.toml"
    config.write_text(text, encoding="utf-8")
    given = {"HOMIE_CONFIG_FILE": str(config), "HOMIE_DATA_DIR": str(folder / "data")}
    return load_settings(given | env)


@pytest.mark.parametrize(
    ("text", "named"),
    [
        ("port = true", "port"),
        ('port = "80"', "port"),
        ("bootstrap_home = false", "bootstrap_home"),
        ('host = ["a"]', "host"),
        ("data_dir = 3", "data_dir"),
        ("switch_on = [1]", "switch_on"),
        ('switch_on = ["a,b.json"]', "switch_on"),
        ("switch_on = true", "switch_on"),
    ],
)
def test_app1_a_setting_of_the_wrong_type_is_refused(tmp_path: Path, text: str, named: str) -> None:
    with pytest.raises(ConfigError, match=f"{named} in the settings file"):
        _load(tmp_path, text, HOMIE_MASTER_KEY=KEY)


def test_app1_the_settings_file_may_list_what_to_switch_on(tmp_path: Path) -> None:
    text = f'port = {PORT}\nswitch_on = ["/a.json", "/b.json"]'

    loaded = load_settings(
        {
            "HOMIE_CONFIG_FILE": str(_written(tmp_path, text)),
            "HOMIE_DATA_DIR": str(tmp_path / "data"),
            "HOMIE_MASTER_KEY": KEY,
        }
    )

    assert loaded.switch_on == (Path("/a.json"), Path("/b.json"))
    assert loaded.port == PORT


def _written(folder: Path, text: str) -> Path:
    path = folder / "listed.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_app1_a_key_in_the_environment_replaces_the_key_file_the_settings_name(
    tmp_path: Path,
) -> None:
    text = f'master_key_file = "{tmp_path / "not-there"}"'

    loaded = load_settings(
        {
            "HOMIE_CONFIG_FILE": str(_written(tmp_path, text)),
            "HOMIE_DATA_DIR": str(tmp_path / "data"),
            "HOMIE_MASTER_KEY": OTHER,
        }
    )

    assert loaded.master_key == OTHER


def test_app1_a_key_file_one_character_short_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "master_key"
    path.write_text(SHORT, encoding="utf-8")
    path.chmod(0o600)

    with pytest.raises(ConfigError, match="too weak"):
        read_key_file(path, tmp_path / "data")


def test_app1_the_folder_made_for_a_key_is_the_owners_alone(tmp_path: Path) -> None:
    create_key_file(tmp_path / "new" / "master_key")

    assert stat.S_IMODE((tmp_path / "new").stat().st_mode) == OWNER_ONLY_FOLDER


def test_app1_a_pipe_in_place_of_the_key_is_refused_without_waiting_for_it(tmp_path: Path) -> None:
    os.mkfifo(tmp_path / "master_key", 0o600)

    with pytest.raises(ConfigError, match="not found as a file"):
        read_key_file(tmp_path / "master_key", tmp_path / "data")


def test_app1_an_engine_amount_may_be_written_as_a_number(tmp_path: Path) -> None:
    text = 'engine = "adk"\nengine_model = "m"\ngoogle_project = "p"\n'
    text += "engine_price_in = 150\nengine_price_out = 750.5\n"

    loaded = load_settings(
        {
            "HOMIE_CONFIG_FILE": str(_written(tmp_path, text)),
            "HOMIE_DATA_DIR": str(tmp_path / "data"),
            "HOMIE_MASTER_KEY": KEY,
        }
    )

    assert loaded.engine.config.price_out_per_million == PRICE_OUT

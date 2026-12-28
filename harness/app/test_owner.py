"""Owner commands at start: install an item switched off, then switch it on (REG-1, APP-1)."""

import json
from pathlib import Path

import pytest

from contracts.generated.homie_request_1 import Request
from harness.app import runtime as runtime_mod
from harness.app.keys import ConfigError
from harness.app.runtime import HomieRuntime
from harness.app.settings import load_settings
from harness.front_door.door import VerifiedCaller

LISTS_MANIFEST = Path(__file__).resolve().parents[2] / "items" / "skills" / "lists" / "item.json"
LISTS_ID = "homie.lists"
MASTER_KEY = "owner-command-key-0123"
ALL_PARTS = ("mic", "speaker", "screen", "light")


def _env(tmp_path: Path, **extra: str) -> dict[str, str]:
    return {"HOMIE_DATA_DIR": str(tmp_path / "data"), "HOMIE_MASTER_KEY": MASTER_KEY, **extra}


def _run(argv: list[str], env: dict[str, str]) -> tuple[int, list[tuple[str, int]]]:
    """Run the real start with a pretend server; return the exit code and what was served."""
    served: list[tuple[str, int]] = []

    def fake_serve(_app: object, *, host: str, port: int) -> None:
        served.append((host, port))

    try:
        runtime_mod.run_cli(argv, env, serve=fake_serve)
    except SystemExit as exc:
        return int(exc.code or 0), served
    return 0, served


def _ask(env: dict[str, str], home_id: str, text: str) -> str:
    runtime = HomieRuntime(load_settings(env))
    caller = VerifiedCaller(home_id, "p1", "p1", ALL_PARTS)
    req = Request(format="homie.request/1", request_id=f"r-{text}", text=text, held=True)
    return runtime.handle_request(caller, req).status


def test_reg1_owner_installs_switched_off_then_switches_on_without_starting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = _env(tmp_path)
    code, served = _run(["--home", "home-a", "--install", str(LISTS_MANIFEST)], env)
    out = capsys.readouterr().out
    assert code == 0
    assert served == []
    assert f"INSTALLED home=home-a item={LISTS_ID} state=off" in out
    assert MASTER_KEY not in out
    registry = HomieRuntime(load_settings(env)).registry
    assert registry.find("home-a", LISTS_ID) is not None
    assert not registry.is_enabled("home-a", LISTS_ID)
    assert _ask(env, "home-a", "shampoo is over") == "unsupported"

    code, served = _run(["--home", "home-a", "--switch-on", LISTS_ID], env)
    out = capsys.readouterr().out
    assert code == 0
    assert served == []
    assert f"SWITCHED_ON home=home-a item={LISTS_ID}" in out
    assert _ask(env, "home-a", "shampoo is over") == "done"
    # Another home stays empty.
    assert HomieRuntime(load_settings(env)).registry.find("home-b", LISTS_ID) is None


def test_reg1_owner_commands_use_the_bootstrap_home_when_no_home_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = _env(tmp_path, HOMIE_BOOTSTRAP_HOME="home-boot")
    argv = ["--install", str(LISTS_MANIFEST), "--switch-on", LISTS_ID]
    code, served = _run(argv, env)
    out = capsys.readouterr().out
    assert code == 0
    assert served == []
    assert f"INSTALLED home=home-boot item={LISTS_ID} state=off" in out
    assert f"SWITCHED_ON home=home-boot item={LISTS_ID}" in out
    assert _ask(env, "home-boot", "shampoo is over") == "done"


def test_app1_owner_command_refuses_bad_input_by_name_and_changes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = _env(tmp_path)
    not_json = tmp_path / "not-json.json"
    not_json.write_text("{not json", encoding="utf-8")
    not_item = tmp_path / "not-item.json"
    not_item.write_text(json.dumps({"format": "homie.item/1", "id": "x"}), encoding="utf-8")
    missing = tmp_path / "missing.json"
    cases = [
        (["--home", "home-a", "--install", str(missing)], "--install: cannot read"),
        (["--home", "home-a", "--install", str(tmp_path)], "--install: cannot read"),
        (["--home", "home-a", "--install", str(not_json)], "--install: not a homie.item/1 item"),
        (["--home", "home-a", "--install", str(not_item)], "--install: not a homie.item/1 item"),
        (["--home", "home-a", "--switch-on", "no.such.item"], "--switch-on: no item no.such.item"),
        (["--install", str(LISTS_MANIFEST)], "--home is needed"),
        (["--home", "home-a", "--switch-on", LISTS_ID, "--issue-code", "home-a"], "on its own"),
    ]
    for argv, named in cases:
        code, served = _run(argv, env)
        err = capsys.readouterr().err
        assert code != 0, argv
        assert served == [], argv
        assert named in err, argv
        assert "{not json" not in err
    assert HomieRuntime(load_settings(env)).registry.find("home-a", "x") is None


def test_app1_start_issues_one_pairing_code_per_issue_code_option(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    argv = ["--issue-code", "home-a", "--issue-code", "home-a", "--issue-code", "home-b"]
    code, served = _run(argv, _env(tmp_path))
    lines = capsys.readouterr().out.splitlines()
    assert code == 0
    assert served == [("127.0.0.1", 8080)]
    assert [line.split(" code=")[0] for line in lines] == [
        "PAIRING_CODE home=home-a",
        "PAIRING_CODE home=home-a",
        "PAIRING_CODE home=home-b",
    ]
    assert len({line.split(" code=")[1] for line in lines}) == len(lines)


@pytest.mark.parametrize("how", ["command", "startup"])
def test_reg1_an_item_with_two_abilities_of_one_id_is_refused_by_name(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], how: str
) -> None:
    manifest = json.loads(LISTS_MANIFEST.read_text(encoding="utf-8"))
    manifest["abilities"] *= 2
    twice = tmp_path / "twice.json"
    twice.write_text(json.dumps(manifest), encoding="utf-8")
    env = _env(tmp_path)
    if how == "command":
        code, served = _run(["--home", "home-a", "--install", str(twice)], env)
        assert code != 0
        assert served == []
        assert "two abilities with one ID" in capsys.readouterr().err
    else:
        boot = env | {"HOMIE_BOOTSTRAP_HOME": "home-a", "HOMIE_SWITCH_ON": str(twice)}
        with pytest.raises(ConfigError, match="two abilities with one ID"):
            _run([], boot)
    assert HomieRuntime(load_settings(env)).registry.find("home-a", LISTS_ID) is None

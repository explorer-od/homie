"""Tests for trial rate validation and isolated shutdown (TST-1, R12, R14)."""

import os
import stat
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "local.sh"


def _fake_docker(bin_dir: Path, log_file: Path, *, fail_up: bool = False) -> None:
    docker = bin_dir / "docker"
    up_exit = "exit 1" if fail_up else "exit 0"
    docker.write_text(
        "#!/bin/sh\n"
        f'printf "%s|%s|%s\\n" "${{COMPOSE_PROJECT_NAME:-default}}" '
        f'"${{LOCAL_FOLDER:-}}" "$*" >> "{log_file}"\n'
        'case "$*" in\n'
        f'  *"up -d"* ) {up_exit} ;;\n'
        '  *"logs "* ) echo "PAIRING_CODE code=P1"; echo "APPROVER_CODE code=A1" ;;\n'
        "esac\n"
        "exit 0\n",
        encoding="utf-8",
    )
    docker.chmod(docker.stat().st_mode | stat.S_IEXEC)


def test_tst1_trial_model_without_rates(tmp_path: Path) -> None:
    """Changing TRIAL_MODEL without TRIAL_PRICE_IN and TRIAL_PRICE_OUT refuses before Docker."""
    adc = tmp_path / "adc.json"
    adc.write_text("{}", encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log_file = tmp_path / "docker.log"
    _fake_docker(bin_dir, log_file)

    env = os.environ | {
        "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
        "LOCAL_FOLDER": str(tmp_path / "homie"),
        "TRIAL_SIGN_IN": str(adc),
        "TRIAL_MODEL": "custom-model",
    }
    env.pop("TRIAL_PRICE_IN", None)
    env.pop("TRIAL_PRICE_OUT", None)

    res = subprocess.run(
        ["/bin/sh", str(SCRIPT), "trial", "demo-proj"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode != 0
    assert "TRIAL_PRICE_IN" in res.stderr
    assert not log_file.exists()


def test_tst1_exit_trial_preserves_running_home(tmp_path: Path) -> None:
    """Both normal trial exit and startup failure tear down only the isolated trial project."""
    adc = tmp_path / "adc.json"
    adc.write_text("{}", encoding="utf-8")
    for fail_up in (False, True):
        run_dir = tmp_path / ("fail" if fail_up else "ok")
        bin_dir = run_dir / "bin"
        bin_dir.mkdir(parents=True)
        log_file = run_dir / "docker.log"
        _fake_docker(bin_dir, log_file, fail_up=fail_up)

        env = os.environ | {
            "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
            "LOCAL_FOLDER": str(run_dir / "homie"),
            "TRIAL_SIGN_IN": str(adc),
            "COMPOSE_PROJECT_NAME": "my-house",
        }
        env.pop("TRIAL_MODEL", None)
        res = subprocess.run(
            ["/bin/sh", str(SCRIPT), "trial", "demo-proj"],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert (res.returncode != 0) is fail_up
        lines = log_file.read_text(encoding="utf-8").splitlines()
        downs = [line for line in lines if "down" in line]
        assert downs
        assert all(line.startswith("my-house-trial|") for line in downs)


def test_tst1_trial_restart_targets_running_trial(tmp_path: Path) -> None:
    """trial-restart targets the isolated trial project and resolved LOCAL_FOLDER."""
    adc = tmp_path / "adc.json"
    adc.write_text("{}", encoding="utf-8")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log_file = tmp_path / "docker.log"
    _fake_docker(bin_dir, log_file)
    folder = (tmp_path / "custom").resolve()
    env = os.environ | {
        "PATH": f"{bin_dir}:{os.environ.get('PATH', '')}",
        "LOCAL_FOLDER": str(folder),
        "TRIAL_SIGN_IN": str(adc),
        "COMPOSE_PROJECT_NAME": "custom-home",
    }
    env.pop("TRIAL_MODEL", None)

    started = subprocess.run(
        ["/bin/sh", str(SCRIPT), "trial", "demo-proj"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert started.returncode == 0, started.stderr
    restarted = subprocess.run(
        ["/bin/sh", str(SCRIPT), "trial-restart"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert restarted.returncode == 0, restarted.stderr
    lines = log_file.read_text(encoding="utf-8").splitlines()
    expected = f"custom-home-trial|{folder}|compose --profile trial restart trial"
    assert lines[-1] == expected
    readme = (SCRIPT.parents[2] / "README.md").read_text(encoding="utf-8")
    assert "tests/standins/local.sh trial-restart" in readme

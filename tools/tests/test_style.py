"""The project's own lint settings refuse code that would drift from the shared style."""

import subprocess
import sys
from pathlib import Path

import pytest

from tools.checks import quality
from tools.checks.result import Context
from tools.tests.helpers import write

ROOT = Path(__file__).resolve().parents[2]
HEAD = '"""A module."""\n\n'


def lint(path: str, source: str) -> tuple[int, str]:
    command = [sys.executable, "-m", "ruff", "check", "--no-cache", "--stdin-filename", path, "-"]
    done = subprocess.run(
        command, cwd=ROOT, input=source, capture_output=True, text=True, check=False
    )
    assert done.returncode in {0, 1}, done.stderr  # anything else is the tool failing
    return done.returncode, done.stdout


@pytest.mark.parametrize(
    ("code", "source"),
    [
        ("D100", "x = 1\n"),
        ("D103", HEAD + "def add() -> None:\n    pass\n"),
        ("TID252", HEAD + "from . import other\n\n__all__ = ['other']\n"),
        ("BLE001", HEAD + "try:\n    x = 1\nexcept Exception:\n    x = 2\n"),
        ("S101", HEAD + "x = 1\nassert x\n"),
        ("DTZ005", HEAD + "import datetime\n\nx = datetime.datetime.now()\n"),
        ("PTH123", HEAD + "x = open('a').read()\n"),
        ("ERA001", HEAD + "# x = compute(1)\n"),
        ("FBT001", HEAD + 'def go(fast: bool) -> None:\n    """Go."""\n'),
        ("N802", HEAD + 'def doIt() -> None:\n    """Do."""\n'),
    ],
)
def test_tol1_style_drift_is_refused(code: str, source: str) -> None:
    status, output = lint("harness/sample.py", source)

    assert status == 1
    assert code in output


def test_tol1_a_test_names_itself_and_may_assert() -> None:
    source = HEAD + "def test_x() -> None:\n    assert True\n"

    assert lint("harness/test_sample.py", source)[0] == 0


@pytest.mark.parametrize(
    ("code", "source"),
    [
        ("S102", HEAD + 'exec("pass")\n'),
        ("S603", HEAD + "import subprocess\n\nsubprocess.run([input()], check=True)\n"),
    ],
)
def test_tol1_an_exemption_does_not_reach_an_unrelated_tool(code: str, source: str) -> None:
    status, output = lint("tools/checks/new_module.py", source)

    assert status == 1
    assert code in output


def test_tol1_a_test_may_start_a_server_and_use_seeded_data() -> None:
    body = "import random\nimport subprocess\nimport sys\n\n\ndef test_x() -> None:\n"
    body += "    seed = random.Random(1).random()\n"
    body += "    subprocess.run([sys.executable, str(seed)], check=True)\n"

    assert lint("harness/test_sample.py", HEAD + body)[0] == 0


def test_tol1_the_gate_itself_refuses_a_bad_sample(tmp_path: Path) -> None:
    settings = (ROOT / "pyproject.toml").read_text()
    write(tmp_path, {"pyproject.toml": settings, "harness/sample.py": HEAD + "from . import x\n"})

    assert "TID252" in str(quality.check_tidy(Context(tmp_path)).findings)

"""The one command that runs the checks."""

from pathlib import Path

import pytest

from tools.checks import later
from tools.checks.__main__ import main, select
from tools.checks.result import Context
from tools.tests.helpers import two_folders, write


def test_tol2_the_full_run_holds_every_check() -> None:
    assert list(select("all")) == [
        "boundaries",
        "specs",
        "wording",
        "keys and packages",
        "tidy",
        "size",
        "tests",
        "formats",
        "journeys",
        "workflows",
        "scope",
        "test-first",
        "weakened tests",
    ]


def test_tol2_the_fast_run_leaves_out_the_slow_checks() -> None:
    fast = select("fast")

    assert "boundaries" in fast
    assert "tests" not in fast
    assert "test-first" not in fast


def test_tol2_an_unknown_word_is_not_a_pass(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["everything"]) == 2
    assert "everything" in capsys.readouterr().err


def test_tol3_the_command_reports_and_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(tmp_path, two_folders() | {"gate/decide.py": "import planner\n"})

    assert main(["fast", "--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "FAILED  boundaries" in out


def test_tol2_formats_without_a_compatibility_checker_fail(tmp_path: Path) -> None:
    assert later.check_formats(Context(write(tmp_path, {"a.md": ""}))).not_applicable
    write(tmp_path, {"contracts/schemas/x.schema.json": "{}"})

    assert not later.check_formats(Context(tmp_path)).passed


def test_tol2_product_code_without_a_journey_fails(tmp_path: Path) -> None:
    assert later.check_journeys(Context(write(tmp_path, {"a.md": ""}))).not_applicable
    write(tmp_path, {"harness/x.py": ""})
    assert not later.check_journeys(Context(tmp_path)).passed
    write(tmp_path, {"tests/journeys/test_shampoo.py": ""})

    assert later.check_journeys(Context(tmp_path)).passed

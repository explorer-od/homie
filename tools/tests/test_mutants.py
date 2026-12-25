"""The deliberate-bug score."""

import json
import runpy
import sys
from pathlib import Path

import pytest

from tools.checks import mutants
from tools.tests.helpers import write


def stats(tmp_path: Path, **counts: int) -> Path:
    return write(tmp_path, {"mutants/mutmut-cicd-stats.json": json.dumps(counts)})


@pytest.mark.parametrize(("killed", "code"), [(90, 0), (89, 1)])
def test_tol2_the_score_must_reach_ninety(tmp_path: Path, killed: int, code: int) -> None:
    assert mutants.judge(stats(tmp_path, killed=killed, total=100, skipped=0)) == code


def test_tol2_mistakes_never_tried_count_against_the_score(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert mutants.judge(stats(tmp_path, killed=50, survived=0, total=100, skipped=0)) == 1
    assert "50%" in capsys.readouterr().out


@pytest.mark.parametrize("counts", [{}, {"killed": 0, "total": 0}])
def test_tol2_no_result_is_a_failure(tmp_path: Path, counts: dict[str, int]) -> None:
    assert mutants.judge(stats(tmp_path, **counts)) == 1


def test_tol2_a_missing_report_is_a_failure(tmp_path: Path) -> None:
    assert mutants.judge(tmp_path) == 1


def test_tol2_the_command_passes_its_exit_code_on(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delitem(sys.modules, "tools.checks.mutants")

    with pytest.raises(SystemExit) as stop:
        runpy.run_module("tools.checks.mutants", run_name="__main__")

    assert stop.value.code == 1

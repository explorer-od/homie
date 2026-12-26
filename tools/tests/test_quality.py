"""Lint, size and coverage checks."""

import json
from pathlib import Path

import pytest

from tools.checks import quality
from tools.checks.result import Context
from tools.checks.runner import ToolMissingError
from tools.tests.helpers import two_folders, write

GOOD = "def add(a: int, b: int) -> int:\n    return a + b\n"
TEST = "from gate.sum import add\n\n\ndef test_gate1_adds() -> None:\n    assert add(1, 2) == 3\n"


def project(tmp_path: Path, **extra: str) -> Context:
    files = two_folders() | {"gate/__init__.py": "", "gate/sum.py": GOOD, "gate/test_sum.py": TEST}
    return Context(
        write(tmp_path, files | {k.replace("__", "/") + ".py": v for k, v in extra.items()})
    )


def text(findings: tuple[object, ...]) -> str:
    return "\n".join(map(str, findings))


def test_tol2_tidy_code_passes(tmp_path: Path) -> None:
    assert text(quality.check_tidy(project(tmp_path)).findings) == ""


def test_tol1_wrong_types_are_refused(tmp_path: Path) -> None:
    bad = "def f() -> int:\n    return 'x'\n"

    assert "pyright" in text(quality.check_tidy(project(tmp_path, gate__bad=bad)).findings)


def test_tol1_unused_import_and_bad_layout_are_refused(tmp_path: Path) -> None:
    found = text(quality.check_tidy(project(tmp_path, gate__bad="import os\nx=1\n")).findings)

    assert "ruff check" in found
    assert "ruff format" in found


def test_tol1_long_files_and_functions_are_refused(tmp_path: Path) -> None:
    long_file = "x = 1\n" * 401
    long_function = "def f() -> None:\n" + "    print()\n" * 61

    found = text(
        quality.check_size(
            project(tmp_path, gate__big=long_file, gate__slow=long_function)
        ).findings
    )

    assert "401 lines, over 400" in found
    assert "f is 62 lines, over 60" in found


def test_tol2_a_missing_tool_is_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(quality, "PYTHON", "/no/such/python")

    with pytest.raises(ToolMissingError):
        quality.check_tidy(project(tmp_path))


def test_tol1_covered_code_passes(tmp_path: Path) -> None:
    result = quality.check_tests(project(tmp_path))

    assert text(result.findings) == ""
    assert "gate 100%" in result.examined


def test_tol1_a_failing_test_is_refused(tmp_path: Path) -> None:
    bad = TEST.replace("== 3", "== 4")

    assert "tests failed" in text(
        quality.check_tests(project(tmp_path, gate__test_sum=bad)).findings
    )


def test_tol1_untested_lines_are_refused_by_folder_level(tmp_path: Path) -> None:
    more = GOOD + "\n\ndef unused() -> int:\n    return 0\n"

    found = text(quality.check_tests(project(tmp_path, gate__sum=more)).findings)

    assert "gate: " in found
    assert "needs 100%" in found


def test_tol2_code_with_no_tests_is_refused(tmp_path: Path) -> None:
    context = Context(write(tmp_path, two_folders() | {"gate/sum.py": GOOD}))

    assert "no test ran" in text(quality.check_tests(context).findings)


def test_tol2_no_code_is_not_applicable(tmp_path: Path) -> None:
    result = quality.check_tests(Context(write(tmp_path, two_folders())))

    assert result.not_applicable


def test_tol2_tests_outside_tools_are_run(tmp_path: Path) -> None:
    config = '[tool.pytest.ini_options]\ntestpaths = ["only"]\npythonpath = ["."]\n'
    context = project(tmp_path, gate__test_sum=TEST.replace("== 3", "== 4"), only__test_ok=TEST)
    write(context.root, {"pyproject.toml": config})

    assert "tests failed" in text(quality.check_tests(context).findings)


def test_tol1_every_level_with_code_needs_every_line() -> None:
    real = Path(__file__).parents[1] / "boundaries.json"
    levels = json.loads(real.read_text())["levels"]

    assert {level["lines"] for level in levels.values()} == {100, None}


@pytest.mark.parametrize("name", ["gate/helpers.py", "gate/__init__.py"])
def test_tol1_no_file_name_escapes_the_count(tmp_path: Path, name: str) -> None:
    never_run = "def unused() -> int:\n    return 0\n"

    context = project(tmp_path)
    write(context.root, {name: never_run})

    assert "needs 100%" in text(quality.check_tests(context).findings)

"""Failure paths: unreadable input, missing files and answers from outside."""

import io
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

from tools.checks import boundaries, documents, guard, history, host, quality, repo
from tools.checks.__main__ import main
from tools.checks.result import Context
from tools.tests.helpers import commit, new_repo, two_folders, write

PROJECT = '[project]\nname = "x"\ndependencies = []\n'


def text(findings: tuple[object, ...]) -> str:
    return "\n".join(map(str, findings))


def done(code: int) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, "", "")


@pytest.mark.parametrize(("codes", "expected"), [([1], 1), ([0, 1], 1), ([0, 0, 0], 0)])
def test_tol2_the_deep_run_fails_when_a_step_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, codes: list[int], expected: int
) -> None:
    answers = iter(codes)

    def fake(*_: object, **__: object) -> subprocess.CompletedProcess[str]:
        return done(next(answers))

    monkeypatch.setattr(subprocess, "run", fake)

    assert main(["deep", "--root", str(tmp_path)]) == expected


def test_tol2_a_map_without_spec_files_is_refused(tmp_path: Path) -> None:
    files = two_folders()
    del files["gate/SPEC.md"]
    files["extra/SPEC.md"] = "# extra\n"
    write(tmp_path, files)

    found = text(boundaries.check_boundaries(Context(tmp_path)).findings)

    assert "extra has a SPEC.md but is not in the map" in found
    assert "is in the map but has no SPEC.md" in found


def test_tol2_a_spec_without_a_may_use_line_is_refused(tmp_path: Path) -> None:
    write(tmp_path, two_folders() | {"gate/SPEC.md": "# gate\n"})

    found = text(boundaries.check_boundaries(Context(tmp_path)).findings)

    assert "May use differs" in found


def test_tol3_code_fences_and_web_links_are_not_followed(tmp_path: Path) -> None:
    page = "```\n[a](missing.md)\n```\n[b](https://example.invalid/x) [c](#here)\n"
    write(tmp_path, two_folders() | {"a.md": page})

    assert "missing.md" not in text(documents.check_specs(Context(tmp_path)).findings)


def test_tol2_a_file_that_cannot_be_parsed_is_reported(tmp_path: Path) -> None:
    broken = {"gate/broken.py": "def (:\n", "uv.lock": "x", "pyproject.toml": PROJECT}
    write(tmp_path, broken)

    assert "cannot be read" in text(quality.check_size(Context(tmp_path)).findings)
    assert guard.check_security(Context(tmp_path)).passed  # size reports it, this must not crash


def test_tol2_a_missing_program_is_reported(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    write(tmp_path, {"a.py": "x = 1\n"})
    monkeypatch.setattr(quality, "PYTHON", str(tmp_path / "no-such-python"))

    with pytest.raises(quality.ToolMissingError):
        quality.check_tidy(Context(tmp_path))


def test_tol2_outside_a_git_repository_files_are_still_listed(tmp_path: Path) -> None:
    write(tmp_path, {"a/b.py": ""})

    assert repo.files(tmp_path) == ["a/b.py"]


def test_tol2_history_checks_without_a_base_are_not_applicable(tmp_path: Path) -> None:
    assert history.check_red(Context(tmp_path)).not_applicable
    assert history.check_weakened(Context(tmp_path)).not_applicable


@pytest.mark.parametrize(
    ("answer", "code"),
    [('{"enforce_admins": {"enabled": true}}', 0), ("{}", 1), ("", 1)],
)
def test_git3_the_nightly_comparison_reads_github_answers(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    answer: str,
    code: int,
) -> None:
    write(tmp_path, {".github/protection.json": '{"enforce_admins": true}'})
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "stdin", io.StringIO(answer))

    assert host.main() == code
    assert ("GIT-3" in capsys.readouterr().out) == bool(code)


def test_git1_local_actions_and_push_only_workflows_need_no_pin(tmp_path: Path) -> None:
    flow = "on:\n  push:\njobs:\n  a:\n    steps:\n      - uses: ./local\n"
    write(tmp_path, {".github/workflows/night.yml": flow})

    assert host.check_workflows(Context(tmp_path)).passed


def test_tol1_a_base_without_a_map_sets_no_old_limits(tmp_path: Path) -> None:
    start = new_repo(tmp_path, {"a.md": ""})
    commit(tmp_path, "docs: map", two_folders())

    assert history.check_weakened(Context(tmp_path, start)).passed


def test_tol1_an_import_from_an_undeclared_package_is_refused(tmp_path: Path) -> None:
    files = {"a.py": "from nowhere.part import thing\n", "uv.lock": "x"}
    write(tmp_path, files | {"pyproject.toml": PROJECT})

    assert "imports nowhere" in text(guard.check_security(Context(tmp_path)).findings)


def test_tol2_a_tool_that_python_cannot_find_is_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def fake(*_: object, **__: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess([], 1, "", "No module named ruff")

    write(tmp_path, {"a.py": "x = 1\n"})
    monkeypatch.setattr(subprocess, "run", fake)

    with pytest.raises(quality.ToolMissingError):
        quality.check_tidy(Context(tmp_path))


def test_tol2_tidy_with_no_python_is_not_applicable(tmp_path: Path) -> None:
    assert quality.check_tidy(Context(write(tmp_path, {"a.md": ""}))).not_applicable


def test_tol2_a_file_no_test_loads_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    write(tmp_path, two_folders() | {"gate/decide.py": "x = 1\n", "loose.py": "y = 1\n"})

    def nothing(*_: object, **__: object) -> subprocess.CompletedProcess[str]:
        return done(0)

    monkeypatch.setattr(subprocess, "run", nothing)

    found = text(quality.check_tests(Context(tmp_path)).findings)

    assert "no test loads this file" in found
    assert "loose.py" not in found


def test_tol1_test_names_without_a_rule_are_ignored_and_methods_are_found(
    tmp_path: Path,
) -> None:
    source = "class TestGate:\n    def test_opens(self) -> None:\n        pass\n"
    write(tmp_path, two_folders() | {"gate/test_open.py": source})

    assert list(repo.test_functions(source)) == ["TestGate::test_opens"]
    assert "test_opens" not in text(documents.check_specs(Context(tmp_path)).findings)


def test_tol2_a_red_run_that_writes_no_report_counts_as_unloadable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    start = new_repo(tmp_path, two_folders())
    commit(tmp_path, "red: GATE-1", {"gate/test_a.py": "def test_gate1_a() -> None: ...\n"})

    def silent(*_: object) -> subprocess.CompletedProcess[str]:
        return done(1)

    monkeypatch.setattr(quality, "run_module", silent)

    assert "could not be loaded" in text(history.check_red(Context(tmp_path, start)).findings)


def test_tol1_one_passing_case_makes_the_whole_test_count_as_passed(tmp_path: Path) -> None:
    start = new_repo(tmp_path, two_folders())
    cases = (
        "import pytest\n\n\n@pytest.mark.parametrize('n', [1, 2, 3])\n"
        "def test_gate1_n(n: int) -> None:\n    assert n != 2\n"
    )
    kept = "def test_gate1_old() -> None: ...\n"
    commit(tmp_path, "docs: old", {"gate/test_n.py": kept})
    commit(tmp_path, "red: GATE-1", {"gate/test_n.py": kept + cases})

    found = text(history.check_red(Context(tmp_path, start)).findings)

    assert "test_gate1_n passed before the code existed" in found
    assert "test_gate1_old passed" not in found


def test_tol1_a_folder_leaving_the_map_and_a_broken_file_are_handled(tmp_path: Path) -> None:
    start = new_repo(tmp_path, two_folders())
    only_gate = two_folders()["tools/boundaries.json"].replace('"planner"', '"other"')
    write(tmp_path, {"tools/boundaries.json": only_gate, "gate/broken.py": "x = (\n"})

    assert history.check_weakened(Context(tmp_path, start)).passed


@pytest.mark.parametrize("module", ["tools.checks.__main__", "tools.checks.host"])
def test_tol2_each_entry_point_passes_its_exit_code_on(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, module: str
) -> None:
    write(tmp_path, {".github/protection.json": '{"enforce_admins": true}'})
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["x", "nonsense"])
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    monkeypatch.delitem(sys.modules, module)

    with pytest.raises(SystemExit) as stop:
        runpy.run_module(module, run_name="__main__")

    assert stop.value.code

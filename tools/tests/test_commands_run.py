"""The exact programs the checks start, what they read and what they print (TOL-2, TOL-3)."""

import io
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from tools.checks import __main__ as command
from tools.checks import history, host, mutants, quality, repo, runner
from tools.checks.result import Context, Finding, Result
from tools.tests.helpers import commit, git, new_repo, policy, two_folders, write

Call = tuple[list[str], dict[str, Any]]


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[Call]:
    """Record every program started instead of starting it."""
    seen: list[Call] = []

    def fake(args: list[str], **options: Any) -> subprocess.CompletedProcess[str]:
        seen.append((args, options))
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake)
    return seen


def test_tol2_the_deep_run_starts_these_steps(tmp_path: Path, calls: list[Call]) -> None:
    assert command.main(["deep", "--root", str(tmp_path)]) == 0

    options = {"cwd": tmp_path, "check": False}
    assert calls == [
        ([sys.executable, "-m", "mutmut", "run"], options),
        ([sys.executable, "-m", "mutmut", "export-cicd-stats"], options),
        ([sys.executable, "-m", "tools.checks.mutants"], options),
    ]


def test_tol3_a_deep_run_that_stops_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def failing(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 3)

    monkeypatch.setattr(subprocess, "run", failing)

    assert command.main(["deep", "--root", str(tmp_path)]) == 1
    assert capsys.readouterr().out == (
        "FAILED  deliberate bugs: mutmut did not finish (rule TOL-2)\n"
    )


def test_tol3_an_unknown_word_is_answered(capsys: pytest.CaptureFixture[str]) -> None:
    assert command.main(["other"]) == 2
    assert capsys.readouterr().err == "unknown word other: use fast, all or deep\n"


def test_tol2_the_fast_run_is_all_but_the_slow_four() -> None:
    slow = {"tests", "scope", "test-first", "weakened tests"}

    assert set(command.select("all")) - set(command.select("fast")) == slow


def test_tol2_the_command_passes_its_options_on(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    seen: list[Context] = []

    def one(context: Context) -> Result:
        seen.append(context)
        return Result("one", examined="1")

    monkeypatch.setattr(command, "CHECKS", {"one": one, "tests": one})
    monkeypatch.chdir(tmp_path)

    assert command.main([]) == 0
    assert command.main(["fast", "--base", "abc"]) == 0
    here = tmp_path.resolve()
    assert seen == [Context(here), Context(here), Context(here, "abc")]
    assert capsys.readouterr().out.startswith("passed  one: 1\npassed  one: 1\n\nall checks passed")


def test_tol3_the_help_names_the_command(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        command.main(["--help"])

    said = capsys.readouterr().out
    assert said.startswith("usage: ./check [-h] [--base BASE] [--root ROOT] [word]")
    assert "compare with this revision" in said


def test_tol2_the_tidy_check_starts_these_tools(tmp_path: Path, calls: list[Call]) -> None:
    write(tmp_path, {"a.py": "", "b/c.py": "", "docs/d.py": "", "e.md": ""})

    assert quality.check_tidy(Context(tmp_path)).passed

    options = {"cwd": tmp_path, "capture_output": True, "text": True, "check": False}
    start = [sys.executable, "-m"]
    assert calls == [
        ([*start, "ruff", "check", "--no-cache", "a.py", "b/c.py"], options),
        ([*start, "ruff", "format", "--check", "--no-cache", "a.py", "b/c.py"], options),
        ([*start, "pyright", "a.py", "b/c.py"], options),
    ]


def test_tol2_the_tests_are_measured_this_way(tmp_path: Path, calls: list[Call]) -> None:
    write(tmp_path, two_folders() | {"gate/a.py": "x = 1\n"})

    assert not quality.check_tests(Context(tmp_path)).passed

    run, report = (args for args, _ in calls)
    data = next(a for a in run if a.startswith("--data-file="))
    start = [sys.executable, "-m", "coverage"]
    tests = ["pytest", "-q", "-p", "no:cacheprovider", "--ignore=mutants", "."]
    assert run == [*start, "run", "--branch", data, "--source=.", "-m", *tests]
    assert Path(data.removeprefix("--data-file=")).name == "data"
    assert report[:5] == [*start, "json", data]
    assert report[5] == "-o"
    assert Path(report[6]).name == "report.json"
    assert all(options["cwd"] == tmp_path for _, options in calls)


@pytest.mark.parametrize("tool", ["ruff", "pyright"])
def test_tol2_a_missing_tool_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tool: str
) -> None:
    def missing(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 1, "", f"No module named {args[2]}")

    monkeypatch.setattr(subprocess, "run", missing)

    with pytest.raises(runner.ToolMissingError, match=rf"^{tool}$"):
        quality.run_module(tmp_path, tool, "check")


def test_tol2_a_missing_python_is_named(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(quality, "PYTHON", "/no/such/python")

    with pytest.raises(runner.ToolMissingError, match=r"^/no/such/python$"):
        quality.run_module(tmp_path, "ruff")


def test_tol3_long_output_is_cut(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def noisy(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 1, " " + "o" * 1999, "e" * 9 + " ")

    monkeypatch.setattr(subprocess, "run", noisy)
    write(tmp_path, two_folders() | {"gate/a.py": "x = 1\n"})

    tidy = quality.check_tidy(Context(tmp_path)).findings[0]
    assert tidy.problem == "o" * 1999 + "e"
    tests = quality.check_tests(Context(tmp_path)).findings[0]
    assert tests.problem == "tests failed\n " + "o" * 1999


def measured(monkeypatch: pytest.MonkeyPatch, files: dict[str, dict[str, int]]) -> None:
    def fake(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        if "json" in args:
            summary = {name: {"summary": numbers} for name, numbers in files.items()}
            Path(args[-1]).write_text(json.dumps({"files": summary}))
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake)


def test_tol2_lines_and_branches_are_added_up_by_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    files = {"gate/a.py": "x\n", "gate/b.py": "x\n", "planner/c.py": "x\n", "loose.py": "x\n"}
    write(
        tmp_path, two_folders() | files | {"gate/__init__.py": "\n", "gate/tests/helpers.py": "x"}
    )
    both = {"covered_lines": 6, "num_statements": 6, "covered_branches": 1, "num_branches": 4}
    lines = {"covered_lines": 9, "num_statements": 10}
    measured(monkeypatch, {"gate/a.py": both, "gate/b.py": lines, "planner/c.py": lines})

    result = quality.check_tests(Context(tmp_path))

    problem = "tests run 80% of lines and branches, needs 100%"
    assert result == Result(
        "tests and coverage",
        (Finding("HOW-proof", "gate", problem, "add tests for the rest"),),
        "gate 80%, planner 90%",
    )


def test_tol2_a_file_with_nothing_to_run_counts_as_covered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write(tmp_path, two_folders() | {"gate/a.py": "# note\n"})
    measured(monkeypatch, {"gate/a.py": {"covered_lines": 0, "num_statements": 0}})

    assert quality.check_tests(Context(tmp_path)).examined == "gate 100%"


ANSWER = {
    "required_status_checks": {"strict": True, "contexts": ["b", "a"]},
    "required_pull_request_reviews": {"required_approving_review_count": 1},
    "enforce_admins": {"enabled": True},
    "allow_force_pushes": {"enabled": False},
    "allow_deletions": {"enabled": False},
}
WANTED = {
    "required_status_checks": ["a", "b"],
    "branch_up_to_date": True,
    "enforce_admins": True,
    "approvals": 1,
    "allow_force_pushes": False,
    "allow_deletions": False,
}


@pytest.mark.parametrize(
    "case",
    [
        (json.dumps(ANSWER), WANTED, ""),
        (
            "{}",
            WANTED | {"extra": 1},
            (
                "GIT-3 required_status_checks: wanted ['a', 'b'], found []\n"
                "GIT-3 branch_up_to_date: wanted True, found False\n"
                "GIT-3 enforce_admins: wanted True, found False\n"
                "GIT-3 approvals: wanted 1, found 0\n"
                "GIT-3 allow_force_pushes: wanted False, found True\n"
                "GIT-3 allow_deletions: wanted False, found True\n"
                "GIT-3 extra: wanted 1, found 'nothing'\n"
            ),
        ),
    ],
)
def test_git3_each_hosted_setting_is_compared(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    case: tuple[str, dict[str, object], str],
) -> None:
    answer, wanted, said = case
    write(tmp_path, {".github/protection.json": json.dumps(wanted)})
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "stdin", io.StringIO(answer))

    assert host.main() == (1 if said else 0)
    assert capsys.readouterr().out == said


@pytest.mark.parametrize(
    ("counts", "said"),
    [
        (
            {"killed": 80, "timeout": 10, "total": 110, "skipped": 10},
            "passed",
        ),
        ({"killed": 89, "total": 100}, "FAILED"),
    ],
)
def test_tol3_the_score_is_said(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], counts: dict[str, int], said: str
) -> None:
    write(tmp_path, {"mutants/mutmut-cicd-stats.json": json.dumps(counts)})

    mutants.judge(tmp_path)

    score = 90 if said == "passed" else 89
    line = f"{said}  deliberate bugs: {score}% caught, needs 90% (rule TOL-2)\n"
    assert capsys.readouterr().out == line


def test_tol3_nothing_tried_scores_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert mutants.judge(tmp_path) == 1
    assert capsys.readouterr().out.startswith("FAILED  deliberate bugs: 0% caught")


def test_tol3_a_check_that_broke_is_explained() -> None:
    def missing(_: Context) -> Result:
        raise runner.ToolMissingError("ruff")

    def broken(_: Context) -> Result:
        raise KeyError("levels")

    results = runner.run({"a": missing, "b": broken}, Context(Path()))

    fix = "install what it needs with `uv sync`, or repair the check"
    assert results == [
        Result("a", (Finding("TOL-2", "a", "a tool it needs is missing: ruff", fix),)),
        Result("b", (Finding("TOL-2", "b", "the check crashed: KeyError: 'levels'", fix),)),
    ]
    text, code = runner.report([*results, Result("c", examined="1")])
    assert code == 1
    assert text.endswith("\npassed  c: 1\n\nFAILED: a, b")
    assert runner.report([Result("c", examined="1")]) == ("passed  c: 1\n\nall checks passed", 0)
    assert runner.report([]) == ("FAILED: no check ran", 1)


def test_tol1_the_map_is_read_whole(tmp_path: Path) -> None:
    text = policy(a=("Critical", ["b"], ["A-1"]), a__b=("Standard", [], []))
    write(tmp_path, {"tools/boundaries.json": text})

    found = repo.load_policy(tmp_path)

    assert found == repo.Policy(
        {
            "a": repo.Folder("Critical", ("b",), ("A-1",)),
            "a/b": repo.Folder("Standard", (), ()),
        },
        {"Critical": 100, "Standard": 90},
    )
    paths = ["a/x.py", "a/b/x.py", "a/b/c/d/x.py", "a/c/x.py", "a", "z/a/x.py"]
    assert [found.owner(p) for p in paths] == ["a", "a/b", "a/b", "a", None, None]


def test_tol1_every_file_is_listed_but_the_ignored_ones(tmp_path: Path) -> None:
    kept = {"b.py": "", "a/यादी c.py": "", "gone.py": ""}
    skipped = {f"{name}/x.py": "" for name in repo.SKIP - {".git"}}
    write(tmp_path, kept | skipped)
    assert repo.files(tmp_path) == ["a/यादी c.py", "b.py", "gone.py"]

    new_repo(tmp_path, {".gitignore": "".join(f"{n}/\n" for n in sorted(repo.SKIP))})
    (tmp_path / "gone.py").unlink()
    write(tmp_path, {"new.py": ""})
    assert repo.files(tmp_path) == [".gitignore", "a/यादी c.py", "b.py", "new.py"]


def test_tol2_git_errors_are_passed_on(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    git(tmp_path, "init", "-q")
    with pytest.raises(repo.GitError, match=r"^fatal: Needed a single revision$"):
        repo.git(tmp_path, "rev-parse", "--verify", "nothing^{commit}", "--")

    def silent(args: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 1, "", " \n")

    monkeypatch.setattr(subprocess, "run", silent)
    with pytest.raises(repo.GitError, match=r"^git status failed$"):
        repo.git(tmp_path, "status")


@pytest.mark.parametrize(
    ("path", "expected"),
    [("a/test_x.py", True), ("test_x.txt", False), ("a/x_test_.py", False), ("test_/x.py", False)],
)
def test_tol1_test_files_are_known_by_name(path: str, *, expected: bool) -> None:
    assert repo.is_test(path) is expected


def test_tol1_test_functions_are_found_by_name_and_content() -> None:
    source = (
        "def test_a(): pass\nasync def test_b(): pass\ndef helper(): pass\n"
        "class A:\n    class B:\n        def test_c(self): pass\n    def other(self): pass\n"
        "    def test_d(self): pass\n"
    )

    found = repo.test_functions(source)

    assert list(found) == ["test_a", "test_b", "A::B::test_c", "A::test_d"]
    spaced = source.replace("def test_a(): pass", "def test_a():\n\n    pass  # same")
    assert repo.test_functions(spaced) == found
    changed = repo.test_functions(source.replace("test_a(): pass", "test_a(): return"))
    assert changed["test_a"] != found["test_a"]


def test_tol2_a_red_commit_is_replayed_cleanly(tmp_path: Path) -> None:
    start = new_repo(tmp_path, two_folders())
    failing = "class TestIt:\n    def test_gate1_a(self) -> None:\n        assert False\n"
    commit(tmp_path, "red: GATE-1", {"gate/test_a.py": failing})
    commit(tmp_path, "green: GATE-1", {"gate/a.py": "x = 1\n"})

    assert history.check_red(Context(tmp_path, start)) == Result("test-first", (), "1 red: commits")
    assert len(git(tmp_path, "worktree", "list").splitlines()) == 1

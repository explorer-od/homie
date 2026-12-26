"""Refusals about history, size, tests and workflows, word for word (TOL-3)."""

import json
from pathlib import Path

import pytest

from tools.checks import guard, history, host, later, quality
from tools.checks.result import Check, Context, Finding, Result
from tools.tests.helpers import commit, new_repo, two_folders, write

SHA = "a" * 40


def test_tol3_test_first_refusals(tmp_path: Path) -> None:
    start = new_repo(tmp_path, two_folders() | {"gate/__init__.py": ""})
    one = "def test_gate1_a() -> None: ...\n"
    two = "from gate.none import x\n\n\ndef test_gate1_b() -> None:\n    assert x\n"
    commit(tmp_path, "red: GATE-1", {"gate/test_a.py": one})
    commit(tmp_path, "red: GATE-1 more", {"gate/test_b.py": two})
    commit(tmp_path, "green: GATE-1", {"gate/test_a.py": one.replace("...", "print()")})

    review = "stop and ask for a review"
    assert history.check_red(Context(tmp_path, start)) == Result(
        "test-first",
        (
            Finding(
                "CON-10", "gate/test_a.py", "test_gate1_a changed after its red: commit", review
            ),
            Finding(
                "CON-10",
                "gate/test_a.py",
                "test_gate1_a passed before the code existed",
                "make the test demand the behaviour",
            ),
            Finding(
                "CON-10",
                "gate/test_b.py",
                "test_gate1_b could not be loaded at its red: commit",
                "add empty stubs in the red: commit",
            ),
        ),
        "2 red: commits",
    )


def test_tol3_code_without_a_red_commit(tmp_path: Path) -> None:
    start = new_repo(tmp_path, two_folders())
    commit(tmp_path, "tidy: x", {"gate/tidy.py": ""})
    commit(tmp_path, "docs: x", {"gate/docs.py": ""})
    commit(tmp_path, "green: x", {"gate/a.md": "", "gate/test_a.py": "", "gate/z.py": ""})

    assert history.check_red(Context(tmp_path, start)) == Result(
        "test-first",
        (
            Finding(
                "CON-10",
                "gate/z.py",
                "code changed but there is no red: commit",
                "commit the failing test first",
            ),
        ),
        "0 red: commits",
    )


def test_tol3_weakening_refusals(tmp_path: Path) -> None:
    tests = "def test_gate1_a() -> None: ...\n"
    start = new_repo(tmp_path, two_folders() | {"gate/test_a.py": tests, "gate/b.py": ""})
    lower = json.loads(two_folders()["tools/boundaries.json"])
    lower["levels"]["Critical"]["lines"] = 95
    lower["folders"]["gate"]["level"] = "Standard"
    write(
        tmp_path,
        {
            "tools/boundaries.json": json.dumps(lower),
            "gate/test_a.py": "",
            "gate/b.py": "import os  # noqa\n",
            "gate/new.py": "x = '# noqa'  # type: ignore\n",
            "gate/note.txt": "# noqa\n",
        },
    )

    up = "limits may go up, never down"
    repair = "remove it and repair the cause"
    assert history.check_weakened(Context(tmp_path, start)) == Result(
        "weakened tests",
        (
            Finding(
                "CON-10", "tools/boundaries.json", "Critical lines went down from 100 to 95", up
            ),
            Finding("CON-10", "tools/boundaries.json", "gate needs less proof than before", up),
            Finding("CON-10", "gate/b.py", "switches a check off", repair),
            Finding("CON-10", "gate/new.py", "switches a check off", repair),
            Finding(
                "CON-10",
                "gate/test_a.py",
                "test_gate1_a was removed",
                "restore it, or ask the owner to approve removing it",
            ),
        ),
        "5 changed files",
    )


def test_tol3_size_refusals_and_the_exact_limits(tmp_path: Path) -> None:
    def function(name: str, lines: int) -> str:
        return f"def {name}() -> None:\n" + "    print()\n" * (lines - 1)

    write(
        tmp_path,
        {
            "a_fine.py": "x = 1\n" * 400,
            "b_long.py": "x = 1\n" * 401,
            "c_fine.py": function("f", 60) + "async " + function("g", 60),
            "d_long.py": function("f", 61) + "async " + function("g", 61),
            "e_broken.py": "def (:\n",
            "docs/f_long.py": "x = 1\n" * 401,
        },
    )

    assert quality.check_size(Context(tmp_path)) == Result(
        "size",
        (
            Finding("HOW-tidy", "b_long.py", "401 lines, over 400", "split it by job"),
            Finding("HOW-tidy", "d_long.py", "f is 61 lines, over 60", "split the function"),
            Finding("HOW-tidy", "d_long.py", "g is 61 lines, over 60", "split the function"),
            Finding("HOW-tidy", "e_broken.py", "cannot be read as Python", "repair it"),
        ),
        "5 files",
    )


@pytest.mark.parametrize(
    ("check", "files", "expected"),
    [
        (
            quality.check_tests,
            {"gate/a.py": "x = 1\n"},
            Result(
                "tests and coverage",
                (Finding("TOL-2", "tests", "no test ran, but there is code", "add tests"),),
            ),
        ),
        (quality.check_tests, {}, Result("tests and coverage", not_applicable="no code yet")),
        (quality.check_tidy, {}, Result("tidy", not_applicable="no Python files")),
        (quality.check_tidy, {"gate/a.py": ""}, Result("tidy", (), "1 files")),
        (later.check_journeys, {}, Result("journeys", not_applicable="no product code yet")),
        (
            later.check_journeys,
            {"harness/a.py": "", "tests/journeys/a.py": "", "other/test_a.py": ""},
            Result(
                "journeys",
                (Finding("CON-10", "tests/journeys", "product code but no journey", "add one"),),
            ),
        ),
        (
            later.check_journeys,
            {"harness/a.py": "", "tests/journeys/test_a.py": ""},
            Result("journeys", (), "1 files, run with the tests"),
        ),
        (later.check_journeys, {"harness/a.md": "", "x/harness/a.py": ""}, None),
        (
            guard.check_scope,
            {},
            Result("scope", not_applicable="no base revision given (--base)"),
        ),
        (
            history.check_red,
            {},
            Result("test-first", not_applicable="no base revision given (--base)"),
        ),
        (
            history.check_weakened,
            {},
            Result("weakened tests", not_applicable="no base revision given (--base)"),
        ),
        (
            host.check_workflows,
            {},
            Result(
                "workflows",
                (Finding("GIT-1", ".github/workflows", "no workflow", "add check.yml"),),
            ),
        ),
    ],
)
def test_tol3_results_word_for_word(
    tmp_path: Path, check: Check, files: dict[str, str], expected: Result | None
) -> None:
    wanted = expected or Result("journeys", not_applicable="no product code yet")

    assert check(Context(write(tmp_path, two_folders() | files))) == wanted


def test_tol3_coverage_refusals(tmp_path: Path) -> None:
    half = "def a() -> int:\n    return 1\n\n\ndef b() -> int:\n    return 2\n"
    tests = "from gate.a import a\n\n\ndef test_gate1_a() -> None:\n    assert a() == 2\n"
    write(
        tmp_path,
        two_folders()
        | {"gate/a.py": half, "gate/test_a.py": tests, "planner/unread.py": "x = 1\n"},
    )

    result = quality.check_tests(Context(tmp_path))

    failed, unread, gate, planner = result.findings
    assert (failed.rule, failed.where, failed.fix) == ("CON-10", "tests", "fix the code")
    assert failed.problem.startswith("tests failed\n")
    assert "test_gate1_a" in failed.problem
    assert unread == Finding("HOW-proof", "planner/unread.py", "no test loads this file", "test it")
    more = "add tests for the rest"
    assert gate == Finding(
        "HOW-proof", "gate", "tests run 75% of lines and branches, needs 100%", more
    )
    assert planner == Finding(
        "HOW-proof", "planner", "tests run 0% of lines and branches, needs 90%", more
    )
    assert result.examined == "gate 75%, planner 0%"


def test_tol3_tidy_refusals(tmp_path: Path) -> None:
    bad = "import os\nx=1\ny: int = 'a'\n"

    result = quality.check_tidy(Context(write(tmp_path, {"a.py": bad})))

    assert [(f.rule, f.where, f.fix) for f in result.findings] == [
        ("HOW-tidy", tool, f"run `uv run {tool}` and repair what it lists")
        for tool in ("ruff check", "ruff format", "pyright")
    ]
    lint, layout, types = (f.problem for f in result.findings)
    assert "F401" in lint
    assert "a.py" in layout
    assert "reportAssignmentType" in types


def workflow(jobs: str, *, top: str = "permissions:\n  contents: read\n") -> str:
    return f"on:\n  pull_request:\n{top}jobs:\n{jobs}"


def test_tol3_workflow_refusals(tmp_path: Path) -> None:
    jobs = (
        "  one:\n    steps:\n      - uses: a/b@v1\n      - uses: ./local\n"
        f"      - uses: a/c@{SHA}\n"
        "  all-checks:\n    needs: [two]\n"
    )
    unsafe = (
        "on:\n  pull_request_target:\njobs:\n  a:\n    contents: write\n    k: ${{ secrets.K }}\n"
    )
    write(
        tmp_path,
        {
            ".github/workflows/check.yml": workflow(jobs),
            ".github/workflows/other.yaml": unsafe,
            ".github/workflows/readme.md": unsafe,
        },
    )
    main, other = ".github/workflows/check.yml", ".github/workflows/other.yaml"
    every = "all-checks must require every job, always"

    assert host.check_workflows(Context(tmp_path)) == Result(
        "workflows",
        (
            Finding("GIT-2", main, "a/b@v1 is not pinned to a commit", "use the full commit id"),
            Finding("GIT-1", main, "all-checks can be skipped", every),
            Finding("GIT-1", main, "all-checks does not wait for one", every),
            Finding("GIT-1", main, "all-checks does not require one to succeed", every),
            Finding(
                "GIT-2",
                other,
                "uses pull_request_target, which trusts outside code",
                "use pull_request",
            ),
            Finding(
                "GIT-2", other, "has no permissions block", "add `permissions: contents: read`"
            ),
            Finding("GIT-2", other, "asks for write access", "pull request jobs only read"),
            Finding("GIT-2", other, "gives a pull request job a secret", "remove it"),
        ),
        "2 files",
    )


def test_tol3_a_missing_final_job(tmp_path: Path) -> None:
    write(tmp_path, {".github/workflows/check.yml": workflow("  one:\n    steps: []\n")})

    assert host.check_workflows(Context(tmp_path)).findings == (
        Finding(
            "GIT-1",
            ".github/workflows/check.yml",
            "there is no all-checks job",
            "all-checks must require every job, always",
        ),
    )

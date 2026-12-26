"""Test-first and weakened-test checks."""

from pathlib import Path

import pytest

from tools.checks import history
from tools.checks.result import Context
from tools.tests.helpers import commit, git, new_repo, policy, two_folders

STUB = "def add(a: int, b: int) -> int:\n    raise NotImplementedError\n"
REAL = "def add(a: int, b: int) -> int:\n    return a + b\n"
TEST = "from gate.sum import add\n\n\ndef test_gate1_adds() -> None:\n    assert add(1, 2) == 3\n"


def base(root: Path) -> str:
    return new_repo(root, two_folders() | {"gate/__init__.py": ""})


def text(findings: tuple[object, ...]) -> str:
    return "\n".join(map(str, findings))


def red(root: Path, rev: str) -> str:
    return text(history.check_red(Context(root, rev)).findings)


def weak(root: Path, rev: str) -> str:
    return text(history.check_weakened(Context(root, rev)).findings)


def test_tol1_red_then_green_passes(tmp_path: Path) -> None:
    start = base(tmp_path)
    commit(tmp_path, "red: GATE-1 adds", {"gate/sum.py": STUB, "gate/test_sum.py": TEST})
    commit(tmp_path, "green: GATE-1 adds", {"gate/sum.py": REAL})

    assert red(tmp_path, start) == ""


def test_tol1_a_test_that_passes_on_the_stub_is_refused(tmp_path: Path) -> None:
    start = base(tmp_path)
    commit(tmp_path, "red: GATE-1", {"gate/sum.py": REAL, "gate/test_sum.py": TEST})

    assert "test_gate1_adds passed before the code existed" in red(tmp_path, start)


def test_tol1_a_red_test_that_cannot_be_loaded_is_refused(tmp_path: Path) -> None:
    start = base(tmp_path)
    commit(tmp_path, "red: GATE-1", {"gate/test_sum.py": TEST})

    assert "could not be loaded" in red(tmp_path, start)


def test_tol1_new_code_without_a_red_commit_is_refused(tmp_path: Path) -> None:
    start = base(tmp_path)
    commit(tmp_path, "green: add", {"gate/sum.py": REAL, "gate/test_sum.py": TEST})

    assert "no red: commit" in red(tmp_path, start)


def test_tol1_a_red_test_edited_later_is_refused(tmp_path: Path) -> None:
    start = base(tmp_path)
    commit(tmp_path, "red: GATE-1", {"gate/sum.py": STUB, "gate/test_sum.py": TEST})
    commit(
        tmp_path,
        "green: GATE-1",
        {"gate/sum.py": REAL, "gate/test_sum.py": TEST.replace("3", "1 + 2")},
    )

    assert "changed after its red: commit" in red(tmp_path, start)


def test_tol2_no_base_revision_is_not_applicable(tmp_path: Path) -> None:
    assert history.check_red(Context(tmp_path)).not_applicable
    assert history.check_weakened(Context(tmp_path)).not_applicable


def test_tol2_an_unknown_base_revision_fails(tmp_path: Path) -> None:
    base(tmp_path)

    with pytest.raises(history.GitError):
        history.check_weakened(Context(tmp_path, "nothing"))


def test_tol1_removed_test_is_refused(tmp_path: Path) -> None:
    base(tmp_path)
    start = commit(tmp_path, "docs: t", {"gate/test_sum.py": TEST})
    commit(tmp_path, "tidy: t", {"gate/test_sum.py": "x = 1\n"})

    assert "test_gate1_adds was removed" in weak(tmp_path, start)


def test_tol1_deleted_test_file_is_refused(tmp_path: Path) -> None:
    base(tmp_path)
    start = commit(tmp_path, "docs: t", {"gate/test_sum.py": TEST})
    git(tmp_path, "rm", "-q", "gate/test_sum.py")
    git(tmp_path, "commit", "-qm", "tidy: t")

    assert "test_gate1_adds was removed" in weak(tmp_path, start)


@pytest.mark.parametrize(
    "line",
    [
        "@pytest.mark.skip",
        "@pytest.mark.xfail",
        "x = 1  # noqa",
        "x = 1  # type: ignore",
        "x = 1  # pyright: ignore",
        "x = 1  # pragma: no cover",
        "pytest.skip('later')",
    ],
)
def test_tol1_new_skips_and_ignores_are_refused(tmp_path: Path, line: str) -> None:
    start = base(tmp_path)
    commit(tmp_path, "green: x", {"gate/sum.py": line + "\n"})

    assert "switches a check off" in weak(tmp_path, start)


def test_tol1_a_lowered_limit_is_refused(tmp_path: Path) -> None:
    start = base(tmp_path)
    lower = two_folders()["tools/boundaries.json"].replace('"lines": 100', '"lines": 80')
    lower = lower.replace('"level": "Critical"', '"level": "Standard"')
    commit(tmp_path, "tidy: limits", {"tools/boundaries.json": lower})

    found = weak(tmp_path, start)

    assert "Critical lines went down from 100 to 80" in found
    assert "gate needs less proof than before" in found


def test_tol1_a_raised_limit_passes(tmp_path: Path) -> None:
    start = base(tmp_path)
    more = policy(gate=("Critical", [], ["GATE-1"]), planner=("Critical", ["gate"], ["PLN-1"]))
    commit(tmp_path, "tidy: limits", {"tools/boundaries.json": more})

    assert weak(tmp_path, start) == ""


def test_tol1_a_merge_answers_only_for_what_it_adds_itself(tmp_path: Path) -> None:
    base(tmp_path)
    git(tmp_path, "checkout", "-qb", "side")
    commit(tmp_path, "docs: side", {"planner/note.md": "n\n"})
    git(tmp_path, "checkout", "-q", "main")
    commit(tmp_path, "green: on main", {"gate/other.py": "x = 1\n"})
    start = git(tmp_path, "rev-parse", "HEAD").strip()
    git(tmp_path, "checkout", "-q", "side")
    git(tmp_path, "merge", "-q", "--no-edit", "main")

    assert red(tmp_path, start) == ""

    git(tmp_path, "checkout", "-qb", "sneaky", "HEAD^")
    git(tmp_path, "merge", "-q", "--no-commit", "main")
    commit(tmp_path, "Merge main", {"gate/extra.py": "y = 2\n"})
    assert "gate/extra.py: code changed but there is no red: commit" in red(tmp_path, start)

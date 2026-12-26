"""Every branch from a task on must prove what that task delivers (CON-10, TOL-1)."""

import json
from pathlib import Path

import pytest

from tools.checks import documents, guard
from tools.checks.result import Context
from tools.tests.helpers import commit, git, new_repo, two_folders

CODE = {"gate/decide.py": "x = 1\n"}
SPEC = "---\nstatus: approved\nfolders: [gate]\n---\n"


def tasks(**states: str) -> str:
    return "# T\n\n" + "".join(f"## {task} · x\n- **State:** {s}\n\n" for task, s in states.items())


def stack(root: Path, due: str, task_list: str) -> str:
    files = two_folders() | CODE | {"specs/003-gate/spec.md": SPEC}
    files["tools/planned.json"] = json.dumps({"GATE-1": due})
    files["specs/003-gate/tasks.md"] = task_list
    return new_repo(root, files)


def on(root: Path, monkeypatch: pytest.MonkeyPatch, name: str, where: str) -> None:
    """Work on a branch, or on a detached commit that CI names with GITHUB_HEAD_REF."""
    detached = where == "ci"
    git(root, "checkout", "-qb", "work" if detached else name)
    commit(root, "green: x", {"gate/more.py": "y = 1\n"})
    monkeypatch.delenv("GITHUB_HEAD_REF", raising=False)
    if detached:
        git(root, "checkout", "-q", "--detach")
        monkeypatch.setenv("GITHUB_HEAD_REF", name)


def untested(root: Path) -> bool:
    return "GATE-1 has code but no test" in str(documents.check_specs(Context(root)).findings)


TWELVE = ("003/T12", {"T03": "done", "T12": "planned", "T13": "planned"})
NINETY_NINE = ("003/T99", {"T99": "planned", "T100": "planned"})


@pytest.mark.parametrize(
    ("plan", "branch", "where"),
    [
        (TWELVE, "003/T13-after", "branch"),
        (TWELVE, "003/T13-after", "ci"),
        (NINETY_NINE, "003/T100-next", "branch"),
    ],
)
def test_tol1_a_branch_after_the_delivering_task_must_prove_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    plan: tuple[str, dict[str, str]],
    branch: str,
    where: str,
) -> None:
    stack(tmp_path, plan[0], tasks(**plan[1]))
    on(tmp_path, monkeypatch, branch, where)

    assert untested(tmp_path)


def test_tol1_task_numbers_are_compared_as_numbers(tmp_path: Path) -> None:
    stack(tmp_path, "003/T99", tasks(T99="planned", T100="building"))

    assert untested(tmp_path)


@pytest.mark.parametrize(
    ("branch", "where"),
    [("003/T012-journey", "branch"), ("003/T012-journey", "ci"), ("003/T2-x", "branch")],
)
def test_tol2_a_task_number_not_written_the_usual_way_is_refused_at_scope(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, branch: str, where: str
) -> None:
    base = stack(tmp_path, "003/T12", tasks(T12="planned"))
    on(tmp_path, monkeypatch, branch, where)

    assert "no spec for this branch" in str(guard.check_scope(Context(tmp_path, base)).findings)


@pytest.mark.parametrize(
    ("branch", "where"),
    [("003/T03-early", "branch"), ("003/T03-early", "ci"), ("004/T13-other", "branch")],
)
def test_tol1_earlier_tasks_and_other_specs_still_wait(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, branch: str, where: str
) -> None:
    stack(tmp_path, *TWELVE[:1], tasks(**TWELVE[1]))
    on(tmp_path, monkeypatch, branch, where)

    assert not untested(tmp_path)


def test_tol1_the_delivering_task_itself_must_prove_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    stack(tmp_path, *TWELVE[:1], tasks(**TWELVE[1]))
    on(tmp_path, monkeypatch, "003/T12", "ci")

    assert untested(tmp_path)

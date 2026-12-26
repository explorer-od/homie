"""Demands that wait for the task which builds the thing."""

import json
from pathlib import Path

import pytest

from tools.checks import documents, guard, history, later, planned
from tools.checks.result import Context
from tools.tests.helpers import commit, git, new_repo, two_folders, write

CODE = {"gate/decide.py": "x = 1\n"}
TASKS = "# T\n\n## T01 · a\n- **State:** {one}\n\n## T02 · b\n- **State:** {two}\n"


def project(root: Path, due: str, one: str = "building", two: str = "planned") -> Path:
    files = two_folders() | CODE
    files["tools/planned.json"] = json.dumps({"GATE-1": due})
    files["specs/003-gate/tasks.md"] = TASKS.format(one=one, two=two)
    return write(root, files)


def untested(root: Path) -> bool:
    return "GATE-1 has code but no test" in str(documents.check_specs(Context(root)).findings)


@pytest.mark.parametrize(
    ("due", "one", "two"),
    [("later", "done", "done"), ("003/T01", "building", "planned"), ("003/T02", "done", "blocked")],
)
def test_tol1_a_listed_rule_waits_for_its_task(
    tmp_path: Path, due: str, one: str, two: str
) -> None:
    assert not untested(project(tmp_path, due, one, two))


@pytest.mark.parametrize(
    ("due", "one", "two"),
    [("003/T01", "done", "planned"), ("003/T01", "planned", "building")],
)
def test_tol1_a_listed_rule_is_demanded_once_its_task_is_over(
    tmp_path: Path, due: str, one: str, two: str
) -> None:
    assert untested(project(tmp_path, due, one, two))


@pytest.mark.parametrize("due", ["003/T09", "004/T01", "soon"])
def test_tol2_a_task_that_does_not_exist_is_refused(tmp_path: Path, due: str) -> None:
    project(tmp_path, due)

    with pytest.raises(ValueError, match=due):
        planned.waiting(tmp_path, "GATE-1")


def test_tol2_no_list_means_nothing_waits(tmp_path: Path) -> None:
    assert planned.load(tmp_path) == {}
    assert not planned.waiting(tmp_path, "GATE-1")


def test_tol1_listing_an_unknown_rule_is_refused(tmp_path: Path) -> None:
    project(tmp_path, "later")
    write(tmp_path, {"tools/planned.json": json.dumps({"GATE-9": "later"})})

    assert "GATE-9" in str(documents.check_specs(Context(tmp_path)).findings)


def test_tol1_the_journey_demand_waits_for_its_task(tmp_path: Path) -> None:
    write(tmp_path, {"harness/a.py": "x = 1\n", "tools/planned.json": '{"journeys": "later"}'})

    assert "later" in later.check_journeys(Context(tmp_path)).not_applicable


@pytest.mark.parametrize("new", [{"GATE-1": "later"}, {"GATE-1": "003/T02", "PLN-1": "later"}])
def test_tol1_the_list_may_not_grow_or_move_later(tmp_path: Path, new: dict[str, str]) -> None:
    base = new_repo(tmp_path, two_folders() | {"tools/planned.json": '{"GATE-1": "003/T02"}'})
    write(tmp_path, {"tools/planned.json": json.dumps(new)})

    assert "may only shrink" in str(history.check_weakened(Context(tmp_path, base)).findings)


def test_tol1_an_entry_may_be_removed(tmp_path: Path) -> None:
    base = new_repo(tmp_path, two_folders() | {"tools/planned.json": '{"GATE-1": "later"}'})
    write(tmp_path, {"tools/planned.json": "{}"})

    assert not history.check_weakened(Context(tmp_path, base)).findings


def test_tol1_folder_rule_files_may_travel_with_the_checks(tmp_path: Path) -> None:
    spec = "---\nstatus: approved\nfolders: [gate, tools]\n---\n"
    base = new_repo(tmp_path, two_folders() | {"specs/003-gate/spec.md": spec})
    git(tmp_path, "checkout", "-qb", "003/T01-gate")
    files = {"gate/SPEC.md": "x\n", "gate/AGENTS.md": "x\n", "tools/x.py": "y = 1\n"}
    commit(tmp_path, "green: x", files)

    assert not guard.check_scope(Context(tmp_path, base)).findings


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (("done", "planned"), ("building", "planned")),
        (("building", "building"), ("building", "blocked")),
    ],
)
def test_tol1_a_demand_already_due_cannot_be_postponed_by_setting_states_back(
    tmp_path: Path, before: tuple[str, str], after: tuple[str, str]
) -> None:
    project(tmp_path, "003/T01", *before)
    base = new_repo(tmp_path, {})
    write(tmp_path, {"specs/003-gate/tasks.md": TASKS.format(one=after[0], two=after[1])})

    assert "waits again" in str(history.check_weakened(Context(tmp_path, base)).findings)


def test_tol1_the_list_cannot_be_deleted(tmp_path: Path) -> None:
    base = new_repo(tmp_path, two_folders() | {"tools/planned.json": '{"GATE-1": "later"}'})
    (tmp_path / "tools/planned.json").unlink()

    assert "was removed" in str(history.check_weakened(Context(tmp_path, base)).findings)


def test_tol1_an_empty_list_file_is_refused(tmp_path: Path) -> None:
    base = new_repo(tmp_path, two_folders() | {"tools/planned.json": '{"GATE-1": "later"}'})
    write(tmp_path, {"tools/planned.json": "\n"})

    assert "is empty" in str(history.check_weakened(Context(tmp_path, base)).findings)


def test_tol1_renaming_the_spec_folder_does_not_postpone_a_due_demand(tmp_path: Path) -> None:
    project(tmp_path, "003/T01", "done")
    base = new_repo(tmp_path, {})
    git(tmp_path, "mv", "specs/003-gate", "specs/003-door")
    write(tmp_path, {"specs/003-door/tasks.md": TASKS.format(one="planned", two="planned")})

    assert "waits again" in str(history.check_weakened(Context(tmp_path, base)).findings)


def test_tol1_other_spec_files_are_not_read_as_task_lists(tmp_path: Path) -> None:
    project(tmp_path, "003/T01", "done")
    write(tmp_path, {"specs/003-gate/spec.md": "x\n"})
    base = new_repo(tmp_path, {})

    assert not history.check_weakened(Context(tmp_path, base)).findings


def test_tol1_a_merged_task_is_over(tmp_path: Path) -> None:
    assert untested(project(tmp_path, "003/T02", "done", "merged"))


def test_tol1_a_merged_task_set_back_is_refused(tmp_path: Path) -> None:
    project(tmp_path, "003/T02", "done", "merged")
    base = new_repo(tmp_path, {})
    write(tmp_path, {"specs/003-gate/tasks.md": TASKS.format(one="done", two="planned")})

    assert "waits again" in str(history.check_weakened(Context(tmp_path, base)).findings)


def test_tol1_the_branch_delivering_a_task_must_prove_it(tmp_path: Path) -> None:
    project(tmp_path, "003/T02", "done", "planned")
    new_repo(tmp_path, {})
    git(tmp_path, "checkout", "-qb", "003/T02-b")

    assert untested(tmp_path)


@pytest.mark.parametrize(
    ("tasks", "problem"),
    [
        ("## T01 · a\n- **Holder:** x\n", "T01 has no state"),
        ("## T01 · a\n- **State:** typo\n", "T01 has the unknown state"),
        (
            "## T01 · a\n- **State:** done\n\n## T01 · b\n- **State:** planned\n",
            "T01 is listed twice",
        ),
        ("## T01 · a\n- **State:** done\n- **State:** planned\n", "T01 has two states"),
    ],
)
def test_tol2_an_unclear_task_record_is_refused(tasks: str, problem: str) -> None:
    with pytest.raises(ValueError, match=problem):
        planned.states_of(tasks)


def test_tol2_a_heading_that_is_not_a_task_needs_no_state() -> None:
    assert planned.states_of("## Notes\nx\n\n## T01 · a\n- **State:** done\n") == {"T01": "done"}


def test_tol1_a_branch_without_a_name_part_must_prove_its_task_too(tmp_path: Path) -> None:
    project(tmp_path, "003/T02", "done", "planned")
    new_repo(tmp_path, {})
    git(tmp_path, "checkout", "-qb", "003/T02")

    assert untested(tmp_path)


def test_tol2_a_branch_that_cannot_name_its_task_is_refused_at_scope(tmp_path: Path) -> None:
    spec = "---\nstatus: approved\nfolders: [gate]\n---\n"
    base = new_repo(tmp_path, two_folders() | {"specs/003-gate/spec.md": spec})
    git(tmp_path, "checkout", "-qb", "003/T02_fix")
    commit(tmp_path, "green: x", CODE)

    assert "no spec for this branch" in str(guard.check_scope(Context(tmp_path, base)).findings)


@pytest.mark.parametrize("value", ["planned-typo", "planned / merged"])
def test_tol2_only_the_whole_state_is_accepted(value: str) -> None:
    with pytest.raises(ValueError, match="T01 has the unknown state"):
        planned.states_of(f"## T01 · a\n- **State:** {value}\n")


def test_tol2_a_task_listed_in_two_folders_is_refused(tmp_path: Path) -> None:
    project(tmp_path, "003/T02", "done", "merged")
    write(tmp_path, {"specs/003-other/tasks.md": TASKS.format(one="planned", two="planned")})

    with pytest.raises(ValueError, match="listed twice"):
        planned.waiting(tmp_path, "GATE-1")


def test_tol2_two_folders_at_the_base_are_refused_too(tmp_path: Path) -> None:
    project(tmp_path, "003/T02", "done", "merged")
    write(tmp_path, {"specs/003-other/tasks.md": TASKS.format(one="planned", two="planned")})
    base = new_repo(tmp_path, {})
    (tmp_path / "specs/003-other/tasks.md").unlink()

    with pytest.raises(ValueError, match="listed twice"):
        history.check_weakened(Context(tmp_path, base))

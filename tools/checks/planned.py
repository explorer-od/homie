"""Demands that wait for the task which builds the thing, listed openly in one file."""

import json
import re
from pathlib import Path

from tools.checks import repo

LIST = "tools/planned.json"
LATER = "later"  # no approved task builds it yet
NOT_STARTED = {"planned", "ready", "blocked", "cancelled"}
OVER = {"done", "merged"}
STATES = NOT_STARTED | OVER | {"active", "building", "built", "review", "queued"}


def parse(text: str) -> dict[str, str]:
    """Read the list from its JSON text."""
    return json.loads(text or "{}")


def load(root: Path) -> dict[str, str]:
    """Read the list of a repository; none means nothing waits."""
    path = root / LIST
    return parse(path.read_text() if path.is_file() else "")


def states_of(tasks: str) -> dict[str, str]:
    """Task number -> its state, from the text of a task list. Unclear records are refused."""
    found: dict[str, str] = {}
    for block in re.split(r"^## ", tasks, flags=re.MULTILINE)[1:]:
        task = block.split(maxsplit=1)[0]
        if not re.fullmatch(r"T\d+", task):
            continue
        states = [s.strip() for s in re.findall(r"^- \*\*State:\*\*(.*)$", block, re.MULTILINE)]
        if task in found:
            raise ValueError(f"tasks.md: {task} is listed twice; keep one heading")
        if len(states) != 1:
            problem = "has two states" if states else "has no state"
            raise ValueError(f"tasks.md: {task} {problem}; give it one State line")
        if states[0] not in STATES:
            known = ", ".join(sorted(STATES))
            raise ValueError(f"tasks.md: {task} has the unknown state {states[0]!r}; use {known}")
        found[task] = states[0]
    return found


def task_lists(root: Path, due: str) -> list[Path]:
    """The task lists of the spec a demand waits for."""
    return sorted(root.glob(f"specs/{due.partition('/')[0]}-*/tasks.md"))


def is_over(task: str, states: dict[str, str]) -> bool:
    """A task is over once it is done or merged, or something after it has started."""
    number = repo.task_number(task)
    later_started = any(
        repo.task_number(t) > number and s not in NOT_STARTED for t, s in states.items()
    )
    return states.get(task) in OVER or later_started


def combine(lists: list[str]) -> dict[str, str]:
    """The states from every task list of one spec; a task may be recorded only once."""
    found: dict[str, str] = {}
    for text in lists:
        states = states_of(text)
        twice = sorted(found.keys() & states.keys())
        if twice:
            raise ValueError(f"tasks.md: {', '.join(twice)} is listed twice; keep one task list")
        found |= states
    return found


def reached(branch: str, due: str) -> bool:
    """True on the branch that delivers a task and on every later task of the same spec."""
    spec, _, task = repo.task_of(branch).partition("/")
    due_spec, _, due_task = due.partition("/")
    return spec == due_spec and repo.task_number(task) >= repo.task_number(due_task)


def waiting(root: Path, name: str) -> bool:
    """True while the thing's task is not over and no branch from that task on is checked."""
    due = load(root).get(name)
    if due is None or due == LATER:
        return due == LATER
    task = due.partition("/")[2]
    states = combine([tasks.read_text() for tasks in task_lists(root, due)])
    if task not in states:
        raise ValueError(f"{LIST}: {name} waits for {due}, which is not a task")
    return not (reached(repo.branch(root), due) or is_over(task, states))

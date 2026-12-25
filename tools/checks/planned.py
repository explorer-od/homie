"""Demands that wait for the task which builds the thing, listed openly in one file."""

import json
import re
from pathlib import Path

LIST = "tools/planned.json"
LATER = "later"  # no approved task builds it yet
NOT_STARTED = {"planned", "blocked"}


def parse(text: str) -> dict[str, str]:
    return json.loads(text or "{}")


def load(root: Path) -> dict[str, str]:
    path = root / LIST
    return parse(path.read_text() if path.is_file() else "")


def states_of(tasks: str) -> dict[str, str]:
    """Task number -> its state, from the text of a task list."""
    found: dict[str, str] = {}
    for block in re.split(r"^## ", tasks, flags=re.M)[1:]:
        state = re.search(r"^- \*\*State:\*\* *(\w*)", block, re.M)
        found[block.split()[0]] = state[1] if state else "planned"
    return found


def task_lists(root: Path, due: str) -> list[Path]:
    return sorted(root.glob(f"specs/{due.partition('/')[0]}-*/tasks.md"))


def is_over(task: str, states: dict[str, str]) -> bool:
    """A task is over once it is done, or something after it has started."""
    later_started = any(t > task and s not in NOT_STARTED for t, s in states.items())
    return states.get(task) == "done" or later_started


def waiting(root: Path, name: str) -> bool:
    """True while the thing's task is not over."""
    due = load(root).get(name)
    if due is None or due == LATER:
        return due == LATER
    task = due.partition("/")[2]
    states: dict[str, str] = {}
    for tasks in task_lists(root, due):
        states |= states_of(tasks.read_text())
    if task not in states:
        raise ValueError(f"{LIST}: {name} waits for {due}, which is not a task")
    return not is_over(task, states)

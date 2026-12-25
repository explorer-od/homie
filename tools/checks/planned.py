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


def _states(root: Path, spec: str) -> dict[str, str]:
    """Task number -> its state, from the spec's task list."""
    found: dict[str, str] = {}
    for tasks in root.glob(f"specs/{spec}-*/tasks.md"):
        for block in re.split(r"^## ", tasks.read_text(), flags=re.M)[1:]:
            state = re.search(r"^- \*\*State:\*\* *(\w*)", block, re.M)
            found[block.split()[0]] = state[1] if state else "planned"
    return found


def waiting(root: Path, name: str) -> bool:
    """True while the thing's task is not over: not done, and nothing after it started."""
    due = load(root).get(name)
    if due is None or due == LATER:
        return due == LATER
    spec, _, task = due.partition("/")
    states = _states(root, spec)
    if task not in states:
        raise ValueError(f"{LIST}: {name} waits for {due}, which is not a task")
    started_after = any(t > task and s not in NOT_STARTED for t, s in states.items())
    return states[task] != "done" and not started_after

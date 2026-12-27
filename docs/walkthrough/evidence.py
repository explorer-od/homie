"""What the tests said about one exact state of the files, and which of homie's functions each test ran.

As a pytest plugin (`-p docs.walkthrough.evidence`, with WALKTHROUGH_EVIDENCE naming the folder to write to) it keeps
the results. The build reads them, and uses them only if no file has changed since.
"""

import datetime
import json
import os
import platform
import sys
from pathlib import Path

import docs.walkthrough.make.repo as here

KEPT = here.HERE / "build.kept"
NAME = "evidence.json"
NOTHING = {"tests": {}, "ran": {}, "names": [], "content": "", "when": "", "where": ""}
RUN = ("harness/", "items/", "contracts/")


def evidence(repo: here.Repo) -> dict:
    """The last results, and whether they are about the files as they are now: fresh, stale or missing."""
    path = KEPT / NAME
    if not path.is_file():
        return {**NOTHING, "state": "missing"}
    found = json.loads(path.read_text(encoding="utf-8"))
    if found["content"] != repo.content():
        return {**NOTHING, "state": "stale", "when": found["when"]}
    return {**found, "state": "fresh"}


class Keeper:
    """Listens to pytest, and to Python itself for the functions that start."""

    def __init__(self, folder: Path) -> None:
        """Get ready to write into this folder."""
        self.folder, self.root = folder, f"{here.HERE.parents[1]}/"
        self.tests: dict[str, str] = {}
        self.ran: dict[str, set[int]] = {}
        self.names: list[str] = []
        self.tool = sys.monitoring.OPTIMIZER_ID

    def pytest_sessionstart(self) -> None:
        """Start to listen."""
        watch = sys.monitoring
        watch.use_tool_id(self.tool, "walkthrough")
        watch.register_callback(self.tool, watch.events.PY_START, self._started)
        watch.set_events(self.tool, watch.events.PY_START)

    def pytest_runtest_logstart(self, nodeid: str) -> None:
        """A new test begins, so every function counts anew."""
        self.names.append(nodeid.split("[")[0])
        sys.monitoring.restart_events()

    def _started(self, code: object, _: int) -> object:
        file = code.co_filename.removeprefix(self.root)
        if self.names and file.startswith(RUN) and "/test_" not in file:
            name = f"{file}#{code.co_qualname.split('.<locals>')[0]}"
            self.ran.setdefault(name, set()).add(len(self.names) - 1)
        return sys.monitoring.DISABLE

    def pytest_runtest_logreport(self, report: object) -> None:
        """Keep the outcome. A test that fails or is skipped at any moment did not pass."""
        for name in {report.nodeid, report.nodeid.split("[")[0]}:
            before = self.tests.get(name, "passed")
            self.tests[name] = report.outcome if before == "passed" else before

    def pytest_sessionfinish(self) -> None:
        """Write everything down."""
        sys.monitoring.free_tool_id(self.tool)
        names = sorted(set(self.names))
        place = {name: number for number, name in enumerate(names)}
        ran = {
            f: sorted({place[self.names[n]] for n in tests})
            for f, tests in sorted(self.ran.items())
        }
        found = {
            "content": os.environ.get("WALKTHROUGH_CONTENT", ""),
            "when": datetime.datetime.now(tz=datetime.UTC).isoformat(timespec="minutes"),
            "where": f"Docker, {platform.system()}, Python {platform.python_version()}",
            "tests": self.tests,
            "names": names,
            "ran": ran,
        }
        (self.folder / NAME).write_text(json.dumps(found), encoding="utf-8")


def pytest_configure(config: object) -> None:
    """Listen only when a folder is given."""
    if folder := os.environ.get("WALKTHROUGH_EVIDENCE"):
        config.pluginmanager.register(Keeper(Path(folder)))

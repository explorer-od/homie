"""Plays a whole test suite once, and notes for each test which lines of the project it ran.

    python -m tellback.reach PROJECT TEST...

It writes {"reached": test} lines, as tellback.record writes its recordings. It is quick, because
it keeps no values. Programs that a test starts are watched too, also when the test stops them.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from tellback.child.sitecustomize import FOLDER, ROOT, Watch
from tellback.data import Data
from tellback.record import send


def ranges(lines: set[int]) -> list[int]:
    """Line numbers as pairs: the first and the last of each row of lines."""
    out: list[int] = []
    for n in sorted(lines):
        if out and out[-1] == n - 1:
            out[-1] = n
        else:
            out += [n, n]
    return out


class Reach:
    """Watches one test after another."""

    def __init__(self, root: Path) -> None:
        self.watch = Watch(str(root))
        self.report: pytest.TestReport | None = None
        self.folder = Path(tempfile.mkdtemp(prefix="tellback-"))
        self.root = str(root)
        start: Any = subprocess.Popen.__init__

        def watched(new: object, *args: Any, **more: Any) -> None:
            env = self.added(os.environ if more.get("env") is None else more["env"])
            start(new, *args, **{**more, "env": env})

        self.patch = pytest.MonkeyPatch()
        self.patch.setattr(subprocess.Popen, "__init__", watched)

    def added(self, env: Mapping[str, str]) -> dict[str, str]:
        """What a test gives a program that it starts, and what that program needs to be watched."""
        here = [str(Path(__file__).parent / "child"), *filter(None, [env.get("PYTHONPATH")])]
        return {**env, "PYTHONPATH": os.pathsep.join(here), ROOT: self.root, FOLDER: str(self.now)}

    def pytest_runtest_setup(self) -> None:
        """Give the programs that this test starts a place to write to."""
        self.now = Path(tempfile.mkdtemp(dir=self.folder))
        self.watch.clear()

    def pytest_runtest_call(self) -> None:
        """Begin right before the test itself."""
        self.watch.clear()
        self.watch.on()

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        """Say what the test ran."""
        if report.when == "call":
            self.watch.off()
        if report.when == "call" or report.outcome != "passed":
            self.report = report
        if report.when == "teardown" and self.report:
            send({"reached": self.told(self.report)})
            self.report = None

    def told(self, report: pytest.TestReport) -> Data:
        """One test: how it ended, and what it ran here and in the programs it started."""
        here, others = self.watch, defaultdict[str, set[int]](set)
        failed, opened = set(here.failed), set(here.opened)
        for file in self.now.iterdir():
            for line in file.read_text(encoding="utf-8").splitlines():
                what, path, *more = line.split("\t")
                if what == "line":
                    others[path].add(int(more[0]))
                elif what == "open":
                    opened.add(path)
                else:
                    failed.add((path, more[0], more[1]))
        return {
            "test": report.nodeid,
            "tags": sorted(k for k in report.keywords if k.isidentifier()),
            "result": report.outcome,
            "took": round(report.duration, 3),
            "ran": {path: ranges(lines) for path, lines in here.lines.items()},
            "elsewhere": {path: ranges(lines) for path, lines in others.items()},
            "asked": sorted(here.asked),
            "failed": sorted(failed),
            "used": sorted(opened),
        }


def main(words: list[str]) -> int:
    """Run these tests of a project, and send which lines they ran."""
    root, path = Path(words[0]).resolve(), [*sys.path]
    sys.path.insert(0, str(root))
    reach = Reach(root)
    try:
        return int(pytest.main(["-q", "-p", "no:cacheprovider", *words[1:]], plugins=[reach]))
    finally:
        shutil.rmtree(reach.folder, ignore_errors=True)
        sys.path[:] = path
        reach.patch.undo()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

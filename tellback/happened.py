"""Plays tests, and tells which kinds of trouble each of them really made.

    python -m tellback.happened PROJECT TEST...

It writes one {"happened": ...} line for each test. Programs that a test starts are watched too.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from tellback.data import Data
from tellback.deeds.sitecustomize import SETTINGS, Deeds
from tellback.facts import LOOKS, RUN, Run
from tellback.record import send

TYPES = ".tellback/types.toml"


class Happened:
    """Watches one test after another."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.says, self.types = self.table(RUN), self.table(TYPES)
        self.folder = self.now = Path(tempfile.mkdtemp(prefix="tellback-"))
        self.deeds = Deeds(*self.settings())
        self.report: pytest.TestReport | None = None
        start: Any = subprocess.Popen.__init__

        def watched(new: object, *args: Any, **more: Any) -> None:
            env = more.get("env")
            start(new, *args, **{**more, "env": None if env is None else self.added(env)})

        self.patch, self.env = pytest.MonkeyPatch(), dict(os.environ)
        self.patch.setattr(subprocess.Popen, "__init__", watched)

    def table(self, path: str) -> Data:
        """One of the project's own tables, or nothing if it has none."""
        file = self.root / path
        return tomllib.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}

    def settings(self) -> tuple[str, str, Data]:
        """What the watching needs to know."""
        return str(self.now), str(self.root), self.says

    def added(self, env: Mapping[str, str]) -> dict[str, str]:
        """What a program gets that a test starts, and what it needs to be watched."""
        here = str(Path(__file__).parent / "deeds")
        paths = [p for p in env.get("PYTHONPATH", "").split(os.pathsep) if p and p != here]
        path = os.pathsep.join([here, *paths])
        return {**env, "PYTHONPATH": path, SETTINGS: json.dumps(self.settings())}

    def pytest_runtest_setup(self) -> None:
        """Give the programs that this test starts a place to write to, however it starts them."""
        self.now = Path(tempfile.mkdtemp(dir=self.folder))
        self.deeds.folder = str(self.now)
        for name, value in self.added(self.env).items():
            self.patch.setenv(name, value)

    def pytest_runtest_call(self) -> None:
        """Begin right before the test itself."""
        self.deeds.keep()
        self.deeds.on()

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        """Say what the test did, once the programs that it started are gone too."""
        if report.when == "call":
            self.deeds.off()
        if report.when == "call" or report.outcome != "passed":
            self.report = report
        if report.when == "teardown" and self.report:
            send({"happened": self.told(self.report)})
            self.report = None

    def told(self, report: pytest.TestReport) -> Data:
        """One test: how it ended, and what of each kind is in its run."""
        others = [
            [json.loads(x) for x in file.read_text(encoding="utf-8").splitlines()]
            for file in sorted(self.now.iterdir())
        ]
        run = Run([self.deeds.kept or [], *others], self.says, self.types.get("saves", {}))
        return {
            "test": report.nodeid,
            "result": report.outcome,
            "seen": {kind: look(run) for kind, (look, _) in LOOKS.items()},
            "owned": run.owned(),
            "crossed": run.crossed(),
        }


def main(words: list[str]) -> int:
    """Play these tests of a project, and send what happened in each."""
    root, path = Path(words[0]).resolve(), [*sys.path]
    sys.path.insert(0, str(root))
    happened = Happened(root)
    try:
        return int(pytest.main(["-q", "-p", "no:cacheprovider", *words[1:]], plugins=[happened]))
    finally:
        shutil.rmtree(happened.folder, ignore_errors=True)
        sys.path[:] = path
        happened.patch.undo()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

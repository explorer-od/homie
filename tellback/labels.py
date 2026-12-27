"""Holds what a person wrote on a scenario against the run and the code."""

import ast
import posixpath
from collections.abc import Iterator

from tellback.data import Data
from tellback.parts import Parts
from tellback.reader import FAKE
from tellback.values import find


class Labels:
    """The labels of the scenarios, and what the code and the runs say about them."""

    def __init__(self, parts: Parts) -> None:
        self.reader, self.types = parts.reader, parts.types

    def pure(self, file: str) -> Iterator[str]:
        """A scenario runs the real thing. What a test puts in its place is refused."""
        for path in (file, posixpath.join(posixpath.dirname(file), "conftest.py")):
            for x in ast.walk(self.reader.trees.get(path, ast.Module([], []))):
                name = str(getattr(x, "id", getattr(x, "arg", getattr(x, "attr", ""))) or "")
                if FAKE.search(name):
                    where = f"{path}:{getattr(x, 'lineno', 0)}"
                    yield (
                        f"{where}: “{name}” takes the place of something real. "
                        "Play the scenario without it, or leave it out"
                    )

    def judge(
        self, kind: str, test: Data, answer: Data, calls: list[Data], result: str
    ) -> Iterator[str]:
        """Whether the run shows what its label says."""
        wanted = self.types.get("kinds", {}).get(kind)
        if wanted is None:
            yield (
                f"{test['id']}: there is no kind “{kind}”. "
                f"Choose from: {', '.join(self.types.get('kinds', {}))}"
            )
            return
        status = find(answer, "status")
        fits = (
            wanted.get("typed")
            or status in wanted.get("status", [])
            or (wanted.get("error") and "raised" in answer)
            or (wanted.get("caught") and any("raised" in c for c in calls))
        )
        if not fits:
            yield (
                f"{test['id']}: it is labelled “{kind}”, "
                f"but the run ended with {status or 'an error'}"
            )
        if result != "passed":
            yield f"{test['id']}: the test {result}"

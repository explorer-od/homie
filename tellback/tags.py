"""Tells what the tests of a project say about themselves: the tags that their authors put on them.

    python -m tellback.tags PROJECT TEST...

It asks pytest, runs no test, and writes one {"tag": ...} line for each tag. When pytest leaves
out a test that is written in a file, it writes none: a tag that nobody saw is no missing test.
"""

import ast
import re
import sys
from collections.abc import Iterator
from inspect import Parameter, Signature, getsourcefile, unwrap
from pathlib import Path

import pytest

from tellback.data import Data
from tellback.reader import FUNCTIONS, names
from tellback.record import send


def takes(*names: str) -> Signature:
    """What a tag takes, each by its place or by its name."""
    return Signature([Parameter(n, Parameter.POSITIONAL_OR_KEYWORD) for n in names])


TAGS = {"proves": takes("rule", "kind"), "still_works": takes("rule")}

NAMED = re.compile(r"(^|/)(test_[^/]*|[^/]*_test)\.py$")
"""The files in which pytest looks for tests, unless a project says otherwise."""


def said(mark: pytest.Mark) -> Data:
    """The rule and the kind of one tag, or what is wrong with one that says too much."""
    try:
        given = TAGS[mark.name].bind_partial(*mark.args, **mark.kwargs).arguments
    except TypeError as error:
        return {"rule": "", "kind": "", "wrong": str(error)}
    return {name: str(given.get(name, "")) for name in ("rule", "kind")}


def written(body: list[ast.stmt], *inside: str) -> Iterator[tuple[str, ...]]:
    """The tests in a file or a class, each with the classes around it."""
    for node in body:
        if isinstance(node, ast.ClassDef):
            yield from written(node.body, *inside, node.name)
        elif isinstance(node, FUNCTIONS) and node.name.startswith("test"):
            yield (*inside, node.name)


def place(item: pytest.Item) -> tuple[str, ...]:
    """The file of a test that pytest found, the classes around it, and its name without a case."""
    classes = [n.name for n in item.listchain() if isinstance(n, pytest.Class)]
    return (str(item.path), *classes, getattr(item, "originalname", item.name))


class Tags:
    """Listens while pytest looks for tests in some files and folders."""

    def __init__(self, root: Path, asked: list[str]) -> None:
        self.root = root.resolve()
        self.asked = {self.root / a for a in asked}
        self.seen: list[pytest.Item] = []
        self.whole = True
        self.failure = ""

    def pytest_itemcollected(self, item: pytest.Item) -> None:
        """A test was found. A plugin can still take it away."""
        self.seen.append(item)

    def pytest_deselected(self, items: list[pytest.Item]) -> None:
        """Some tests were left out, unless a plugin only says that it left out none."""
        self.whole = self.whole and not items

    def left_out(self, items: list[pytest.Item]) -> Iterator[str]:
        """Each test that is written down or was found, and is not among the ones that would run."""
        kept = {id(item) for item in items}
        yield from (item.nodeid for item in self.seen if id(item) not in kept)
        found = {place(item) for item in self.seen}
        # Inherited tests have the collecting subclass in their node ID. Match the
        # original method by its defining file and qualified name as well.
        for item in self.seen:
            if isinstance(item, pytest.Function) and item.cls is not None:
                method = unwrap(item.function)
                if source := getsourcefile(method):
                    found.add((str(Path(source).resolve()), *method.__qualname__.split(".")))
        for name in names(self.root):
            file = self.root / name
            if not self.asked & {file, *file.parents} or not NAMED.search(name):
                continue
            for test in written(ast.parse(file.read_bytes()).body):
                if (str(file), *test) not in found:
                    yield "::".join((name, *test))

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        """Keep the cause of a failed import or marker error in the CLI output."""
        if report.failed:
            self.failure = report.longreprtext.splitlines()[-1]

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        """Send every tag of every test that was found, or none when some were left out."""
        if self.failure:
            pytest.exit(self.failure, returncode=2)
        if not self.whole:
            pytest.exit("Incomplete collection: tests were deselected", returncode=2)
        if out := [*self.left_out(session.items)]:
            more = f" and {len(out) - 1} more" if out[1:] else ""
            pytest.exit(f"Incomplete collection: pytest left out {out[0]}{more}", returncode=2)
        for item in session.items:
            told: list[Data] = []
            for mark in (m for m in item.iter_markers() if m.name in TAGS):
                tag = {"test": item.nodeid, "tag": mark.name, **said(mark)}
                # Looked for in one case: the cases of a test share its tags.
                twice = {"rule": "", "kind": "", "wrong": "the same tag twice"}
                send({"tag": tag | twice if tag in told else tag})
                told.append(tag)


def main(words: list[str]) -> int:
    """Look for the tests, and send their tags."""
    path = [*sys.path]
    sys.path.insert(0, str(Path(words[0]).resolve()))
    own = ["-q", "--strict-markers", "--collect-only", "-p", "no:cacheprovider"]
    try:
        return int(pytest.main([*own, *words[1:]], plugins=[Tags(Path(words[0]), words[1:])]))
    finally:
        sys.path[:] = path


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

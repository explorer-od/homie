"""Tells what the tests of a project say about themselves: the tags that their authors put on them.

    python -m tellback.tags PROJECT TEST...

It asks pytest, runs no test, and writes one {"tag": ...} line for each tag.
"""

import sys
from inspect import Parameter, Signature
from pathlib import Path

import pytest

from tellback.data import Data
from tellback.record import send


def takes(*names: str) -> Signature:
    """What a tag takes, each by its place or by its name."""
    return Signature([Parameter(n, Parameter.POSITIONAL_OR_KEYWORD) for n in names])


TAGS = {"proves": takes("rule", "kind"), "still_works": takes("rule")}


def said(mark: pytest.Mark) -> Data:
    """The rule and the kind of one tag, or what is wrong with one that says too much."""
    try:
        given = TAGS[mark.name].bind_partial(*mark.args, **mark.kwargs).arguments
    except TypeError as error:
        return {"rule": "", "kind": "", "wrong": str(error)}
    return {name: str(given.get(name, "")) for name in ("rule", "kind")}


class Tags:
    """Listens while pytest looks for tests."""

    def pytest_deselected(self, items: list[pytest.Item]) -> None:
        """A filtered collection cannot establish the full claim count."""
        if items:
            pytest.exit("Incomplete collection: tests were deselected", returncode=2)

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        """Send every tag of every test that was found."""
        for item in session.items:
            for mark in (m for m in item.iter_markers() if m.name in TAGS):
                send({"tag": {"test": item.nodeid, "tag": mark.name, **said(mark)}})


def main(words: list[str]) -> int:
    """Look for the tests, and send their tags."""
    path = [*sys.path]
    sys.path.insert(0, str(Path(words[0]).resolve()))
    own = ["-q", "--collect-only", "-p", "no:cacheprovider"]
    try:
        return int(pytest.main([*own, *words[1:]], plugins=[Tags()]))
    finally:
        sys.path[:] = path


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

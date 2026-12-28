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

    whole = True

    def pytest_deselected(self, items: list[pytest.Item]) -> None:
        """Some tests were left out, unless a plugin only says that it left out none."""
        self.whole = self.whole and not items

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        """Send every tag of every test that was found, or none when some were left out."""
        if not self.whole:
            pytest.exit("Incomplete collection: tests were deselected", returncode=2)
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
    own = ["-q", "--collect-only", "-p", "no:cacheprovider"]
    try:
        return int(pytest.main([*own, *words[1:]], plugins=[Tags()]))
    finally:
        sys.path[:] = path


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

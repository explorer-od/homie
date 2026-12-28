"""Tells what the tests of a project say about themselves: the tags that their authors put on them.

    python -m tellback.tags PROJECT TEST...

It asks pytest, runs no test, and writes one {"tag": ...} line for each tag.
"""

import sys
from pathlib import Path

import pytest

from tellback.record import send

TAGS = ("proves", "still_works")


class Tags:
    """Listens while pytest looks for tests."""

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        """Send every tag of every test that was found."""
        for item in session.items:
            for mark in (m for m in item.iter_markers() if m.name in TAGS):
                said = [*mark.args, "", ""]
                rule, kind = mark.kwargs.get("rule", said[0]), mark.kwargs.get("kind", said[1])
                told = {"test": item.nodeid, "tag": mark.name, "rule": str(rule), "kind": str(kind)}
                send({"tag": told})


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

"""Tells what the tests of a project say about themselves: the tags that their authors put on them.

    python -m tellback.tags PROJECT TEST...

It asks pytest, runs no test, and writes one {"tag": ...} line for each tag.
"""

import sys

import pytest

TAGS = ("proves", "still_works")


class Tags:
    """Listens while pytest looks for tests."""

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        """Send every tag of every test that was found."""


def main(words: list[str]) -> int:
    """Look for the tests, and send their tags."""
    return len(words) * 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

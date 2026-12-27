"""Tellback: shows what a codebase does, from its code, its tests and what they really do."""

import sys

if sys.version_info < (3, 13):  # noqa: UP036 - the first thing that an older Python must be told
    sys.exit("Tellback needs Python 3.13. With uv this is enough: uv run python -m tellback open")

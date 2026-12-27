"""Tellback: shows what a codebase does, from its code, its tests and what they really do."""

import sys

NEEDED = 0x030D0000
"""Python 3.13, as Python itself writes it. An older one must be told that first."""

if sys.hexversion < NEEDED:
    sys.exit("Tellback needs Python 3.13. With uv this is enough: uv run python -m tellback open")

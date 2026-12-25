"""Schema files are the source of every message format. Python is made from them."""

from pathlib import Path
from typing import Any

from tools.checks.result import Context, Result


class SchemaError(ValueError):
    """A format file says something we can't turn into a checked type."""


def make(root: Path, schema: dict[str, Any]) -> str:
    raise NotImplementedError


def write_all(root: Path) -> None:
    raise NotImplementedError


def check(context: Context) -> Result:
    raise NotImplementedError

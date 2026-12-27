"""Shows the log to the person who runs the server (REC-5)."""

import re
from pathlib import Path

TRACE = re.compile(r"tr-[0-9a-f]{12}")
HEAD = ("time", "level", "trace", "event")


def show_log(folder: Path, wanted: str, now_s: float) -> str:
    """The last day's lines, only its problems, or every line of one request."""
    raise NotImplementedError

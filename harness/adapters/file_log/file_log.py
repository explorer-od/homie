"""Log lines in one file a day on this computer, written by a thread of its own (ADP-1).

Homie never waits for this: a line is put in a short queue, and the thread writes it. A line that
can't be put in the file goes to the server's own output instead. The next line that can be
written is preceded by one that says how many are missing.
"""

from collections.abc import Iterator
from pathlib import Path
from typing import TextIO

from harness.ports.errors import PortError
from harness.ports.log import LogLine, LogPort, Value

KEEP_DAYS = 14
DAY_BYTES = 10_000_000
WAITING_LINES = 1000
FILES = "homie-*.jsonl"


class FileLog:
    """Writes each line as JSON. A caller never waits for the disk."""

    ERRORS: tuple[type[PortError], ...] = LogPort.ERRORS

    def __init__(
        self,
        folder: Path,
        *,
        spare: TextIO | None = None,
        keep_days: int = KEEP_DAYS,
        day_bytes: int = DAY_BYTES,
        waiting_lines: int = WAITING_LINES,
    ) -> None:
        del folder, spare, keep_days, day_bytes, waiting_lines

    def write(self, line: LogLine, *, deadline_s: float) -> None:
        """Hand the line to the writing thread, or raise in time and count it as lost."""
        raise NotImplementedError

    def flush(self, *, deadline_s: float) -> None:
        """Wait until the lines handed over so far have been written."""
        raise NotImplementedError


def read_log(folder: Path) -> Iterator[dict[str, Value]]:
    """Every whole line still kept, oldest first."""
    raise NotImplementedError

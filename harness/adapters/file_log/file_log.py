"""Log lines in one file a day on this computer, written by a thread of its own (ADP-1).

Homie never waits for this: a line is put in a short queue, and the thread writes it. A line that
can't be put in the file goes to the server's own output instead. So does one that finds no room
in the queue, once the thread gets on. The next line that can be written is preceded by one that
says how many are missing.
"""

import errno
import json
import os
import queue
import sys
import threading
from collections import deque
from collections.abc import Iterator
from contextlib import suppress
from datetime import date, timedelta
from pathlib import Path
from typing import TextIO, cast

from harness.ports.errors import PortError, PortTimeoutError
from harness.ports.log import LogLine, LogPort, Value, record_of

KEEP_DAYS = 14
LAST_WORDS = b'"event":"log.full"}\n'
LAST_BYTES = 100  # more than the line that says a day is full takes
DAY_BYTES = 10_000_000 - LAST_BYTES
WAITING_LINES = 1000
FILES = "homie-*.jsonl"


def _text(line: LogLine) -> str:
    return json.dumps(record_of(line), separators=(",", ":")) + "\n"


class FileLog:
    """Writes each line as JSON. A caller never waits for the disk.

    ``day_bytes`` is for the lines of a day; the one that says the day is full comes on top.
    """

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
        self._folder = folder
        self._spare = spare
        self._keep_days = keep_days
        self._day_bytes = day_bytes
        self._waiting: queue.Queue[LogLine | threading.Event] = queue.Queue(waiting_lines)
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._missing = 0
        self._aside: deque[LogLine] = deque(maxlen=waiting_lines)

    def write(self, line: LogLine, *, deadline_s: float) -> None:
        """Hand the line to the writing thread, or raise in time and count it as lost."""
        try:
            self._put(line, deadline_s)
        except PortTimeoutError:
            self._aside.append(line)
            self._count(1)
            raise

    def flush(self, *, deadline_s: float) -> None:
        """Wait until the lines handed over so far have been written."""
        written = threading.Event()
        self._put(written, deadline_s)
        if not written.wait(deadline_s):
            raise PortTimeoutError("log lines are still waiting to be written")

    def _put(self, job: LogLine | threading.Event, deadline_s: float) -> None:
        if deadline_s <= 0:
            raise PortTimeoutError("log deadline exceeded")
        with self._lock:
            # Started by the first line, so a start that is refused leaves no trace on the disk.
            if self._thread is None:
                self._thread = threading.Thread(target=self._work, name="log", daemon=True)
                self._thread.start()
        try:
            self._waiting.put(job, timeout=deadline_s)
        except queue.Full:
            raise PortTimeoutError("too many log lines are waiting") from None

    def _count(self, lines: int) -> None:
        with self._lock:
            self._missing += lines

    def _work(self) -> None:
        while True:
            job = self._waiting.get()
            if isinstance(job, threading.Event):
                job.set()
            else:
                self._keep(job)
            while self._aside:
                self._show(_text(self._aside.popleft()))

    def _keep(self, line: LogLine) -> None:
        """Write one line to its day's file, or to the server's own output if that fails."""
        text, missing = _text(line), self._missing
        note = LogLine(line.at_s, "log.lost", fields={"lines": missing})
        try:
            whole = self._append(line, (_text(note) if missing else "") + text)
        except OSError:
            self._count(1)
            self._show(text)
            return
        self._count(-missing if whole else 1)

    def _show(self, text: str) -> None:
        """Write a line that is not in the file to the server's own output."""
        with suppress(OSError, ValueError):  # no output to write to either: it is counted
            spare = self._spare or sys.stderr
            spare.write(text)
            spare.flush()

    def _append(self, line: LogLine, text: str) -> bool:
        """Add the text to the day's file whole or not at all; False once that day is full."""
        day = str(record_of(line)["time"])[:10]
        self._folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        path = self._folder / FILES.replace("*", day)
        file = os.open(path, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            size = os.fstat(file).st_size
            if not size:
                self._forget_before(date.fromisoformat(day) - timedelta(days=self._keep_days - 1))
            # Asked of the file and not remembered, so a restart says it no second time.
            if os.pread(file, LAST_BYTES, max(0, size - LAST_BYTES)).endswith(LAST_WORDS):
                return False
            fits = size + len(text) <= self._day_bytes
            if not fits:
                text = _text(LogLine(line.at_s, "log.full"))
            data = text.encode()
            if os.write(file, data) < len(data):
                os.ftruncate(file, size)
                raise OSError(errno.ENOSPC, "no room for a whole line")
            return fits
        finally:
            os.close(file)

    def _forget_before(self, first: date) -> None:
        for path in self._folder.glob(FILES):
            if path.name < FILES.replace("*", first.isoformat()):
                path.unlink(missing_ok=True)


def read_log(folder: Path) -> Iterator[dict[str, Value]]:
    """Every whole line still kept, oldest first."""
    for path in sorted(folder.glob(FILES)):
        for text in path.read_text(encoding="utf-8", errors="replace").splitlines():
            with suppress(ValueError):  # a line cut off by a power failure
                found: object = json.loads(text)
                if isinstance(found, dict):
                    yield cast("dict[str, Value]", found)

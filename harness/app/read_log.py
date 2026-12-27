"""Shows the log to the person who runs the server (REC-5)."""

import math
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

from harness.adapters.file_log.file_log import read_log
from harness.app.keys import ConfigError
from harness.ports.log import Value

TRACE = re.compile(r"tr-[0-9a-f]{12}")
HEAD = ("time", "level", "trace", "event")


def _shown(line: dict[str, Value]) -> str:
    time, level, trace, event = (str(line.get(name, "")) for name in HEAD)
    more = " ".join(f"{name}={value}" for name, value in line.items() if name not in HEAD)
    return f"{time}  {level:<5}  {trace:<15}  {event:<18}  {more}".rstrip()


def show_log(folder: Path, wanted: str, now_s: float) -> str:
    """The last day's lines, only its problems, or every line of one request."""
    if wanted not in ("all", "problems") and not TRACE.fullmatch(wanted):
        raise ConfigError("--log takes all, problems or a trace such as tr-0123456789ab")
    # Rounded up to the millisecond and written like the lines, so that text compares as time.
    day_ago = datetime.fromtimestamp(math.ceil(now_s * 1000) / 1000, UTC) - timedelta(days=1)
    since = day_ago.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    lines = [
        _shown(line)
        for line in read_log(folder)
        if (
            line.get("trace") == wanted
            if wanted not in ("all", "problems")
            else str(line.get("time")) >= since and (wanted == "all" or line.get("level") != "info")
        )
    ]
    return "\n".join(lines or ["No such lines in the log."]) + "\n"

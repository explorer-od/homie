"""Log port, the fixed list of what a log line may hold, and an in-memory fake (PRT-1, PRT-2).

A line holds numbers, ids and words from the lists below, never a sentence. A value that does not
fit its field is written as "?", so nothing a person said can get in through a mistake.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal, Protocol

from harness.ports.errors import PortError, PortTimeoutError

Level = Literal["info", "warn", "error"]
Value = str | int | float | bool
UNFIT = "?"

# Every line there is, with the level it starts at and the fields it may have.
EVENTS: Mapping[str, tuple[Level, frozenset[str]]] = {
    "server.started": ("info", frozenset()),
    "server.stopping": ("info", frozenset()),
    "request.arrived": ("info", frozenset({"patch", "kind", "language", "chars"})),
    "request.understood": ("info", frozenset({"result", "item", "ability"})),
    "request.refused": ("warn", frozenset({"reason"})),
    "gate.decided": ("info", frozenset({"verdict", "reason", "item", "ability"})),
    "ability.ended": (
        "info",
        frozenset({"item", "ability", "status", "reason", "error", "saved", "repeat", "ms"}),
    ),
    "engine.ended": (
        "info",
        frozenset({"status", "reason", "error", "rounds", "tokens_in", "tokens_out"})
        | frozenset({"cost", "ms", "profile"}),
    ),
    "request.crashed": ("error", frozenset({"error", "place"})),
    "request.answered": ("info", frozenset({"status", "ms"})),
    "answer.sent": ("info", frozenset()),
    "answer.lost": ("warn", frozenset({"error"})),
    "door.refused": ("warn", frozenset({"step", "reason", "error"})),
    "message.failed": ("warn", frozenset({"patch", "error"})),
    "log.lost": ("error", frozenset({"lines"})),
    "log.full": ("error", frozenset()),
}
FIELD_NAMES = frozenset(name for _level, fields in EVENTS.values() for name in fields)
# Outcomes that raise a line's level.
RAISES: Mapping[tuple[str, Value], Level] = {
    ("verdict", "no"): "warn",
    ("reason", "unavailable"): "error",
    ("status", "refused"): "warn",
    ("status", "unsupported"): "warn",
    ("status", "limit"): "warn",
    ("status", "failed"): "error",
    ("status", "uncertain"): "error",
}
LEVELS: tuple[Level, ...] = ("info", "warn", "error")
# Fields whose value is one word of a fixed list.
WORDS: Mapping[str, frozenset[str]] = {
    "kind": frozenset({"request", "approval"}),
    "result": frozenset({"match", "ask", "unsupported"}),
    "verdict": frozenset({"yes", "no", "ask"}),
    "status": frozenset({"done", "refused", "ask", "failed", "unsupported", "uncertain"})
    # How a turn of the engine ended.
    | frozenset({"finished", "waiting", "limit"}),
    "saved": frozenset({"yes", "no", "unknown"}),
    "step": frozenset({"pair", "key", "hello"}),
    "reason": frozenset(
        # The front door and the runtime, then the gate, the runner and the store.
        {"unauthorized", "rate_limited", "unavailable", "name_taken", "only_approves", "too_long"}
        | {"stopping"}
        | {"allowed", "changed_item", "forbidden_action", "missing_fact", "missing_parts"}
        | {"needs_approval", "not_allowed", "private_to_phone", "unclassified_tool", "wider_yes"}
        | {"unknown_ability", "added", "called", "changed_ability", "execution_error", "exists"}
        | {"invalid_decision", "listed", "no_tools", "timeout", "undeclared_collection", "undone"}
        | {"changed", "expired", "missing", "removed", "wrong_collection"}
        # The jobs of the engine: why a step was not taken, or the engine not asked.
        | {"not_available", "not_an_entry", "declined", "removed_patch", "cut_off", "no_undo"}
        | {"no_budget", "no_clock"}
    ),
}
# Fields whose value has a fixed shape: ids Homie made, ids from an installed item, and code.
SHAPES: Mapping[str, re.Pattern[str]] = {
    "trace": re.compile(r"(tr-[0-9a-f]{12})?"),
    "patch": re.compile(r"patch-[0-9a-f]{12}"),
    "language": re.compile(r"[a-z]{2,3}"),
    "item": re.compile(r"[a-z0-9][a-z0-9._-]{0,63}"),
    "ability": re.compile(r"[a-z0-9][a-z0-9._-]{0,63}"),
    "profile": re.compile(r"[a-z0-9][a-z0-9._-]{0,63}"),
    "error": re.compile(r"[A-Z][A-Za-z0-9]{0,63}"),
    "place": re.compile(r"[a-z0-9_][a-z0-9_/]{0,119}\.py:[0-9]{1,5}"),
}
NUMBERS = frozenset({"chars", "ms", "lines", "rounds", "tokens_in", "tokens_out"})
DECIMALS = frozenset({"cost"})


@dataclass(frozen=True)
class LogLine:
    """One thing that happened. The lines of one request share a trace."""

    at_s: float
    event: str
    trace: str = ""
    fields: Mapping[str, Value] = field(default_factory=dict[str, Value])


class Record(dict[str, Value]):
    """A line as it is written. Asked for a name that is on no list, it answers with the mark."""

    def __missing__(self, name: str) -> Value:
        """The mark stands for every name that was kept out of the line."""
        if name in FIELD_NAMES:
            raise KeyError(name)
        return UNFIT


def _fitted(name: str, value: Value) -> Value:
    """The value if it fits its field, or the mark that says it did not."""
    if name in WORDS:
        fits = value in WORDS[name]
    elif name in SHAPES:
        fits = isinstance(value, str) and SHAPES[name].fullmatch(value) is not None
    else:
        fits = type(value) is (int if name in NUMBERS else float if name in DECIMALS else bool)
    return value if fits else UNFIT


def record_of(line: LogLine) -> Record:
    """The line as it is written: time, level, trace, event, then its fields.

    The name of a field that is on no list is written as the mark too, since it could hold words.
    """
    level, known = EVENTS.get(line.event, ("error", frozenset[str]()))
    fields = {
        name if name in FIELD_NAMES else UNFIT: _fitted(name, value) if name in known else UNFIT
        for name, value in line.fields.items()
    }
    for name, value in fields.items():
        level = max(level, RAISES.get((name, value), level), key=LEVELS.index)
    at = datetime.fromtimestamp(line.at_s, UTC).isoformat(timespec="milliseconds")
    return Record(
        {
            "time": at.replace("+00:00", "Z"),
            "level": level,
            "trace": _fitted("trace", line.trace),
            "event": line.event if line.event in EVENTS else UNFIT,
            **fields,
        }
    )


class LogPort(Protocol):
    """Where log lines go."""

    ERRORS: tuple[type[PortError], ...] = (PortTimeoutError,)

    def write(self, line: LogLine, *, deadline_s: float) -> None:
        """Hand over one line, or raise in time and count the line as lost."""
        ...

    def flush(self, *, deadline_s: float) -> None:
        """Wait until every line handed over is where a person can read it."""
        ...


class FakeLog:
    """In-memory log for tests."""

    ERRORS: tuple[type[PortError], ...] = LogPort.ERRORS

    def __init__(self) -> None:
        self.lines: list[dict[str, Value]] = []
        self.fail_timeout = False

    def write(self, line: LogLine, *, deadline_s: float) -> None:
        """Keep the line as it would be written."""
        self.flush(deadline_s=deadline_s)
        self.lines.append(record_of(line))

    def flush(self, *, deadline_s: float) -> None:
        """Nothing waits here; fail only when asked to."""
        if deadline_s <= 0 or self.fail_timeout:
            raise PortTimeoutError("log deadline exceeded")

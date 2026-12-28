"""Tells a real difference from a value that is another one in every run, by playing both again."""

import json
import re
from collections.abc import Iterable

from tellback.data import Data

NOISE = re.compile(
    r"0x[0-9a-f]+|\b\d{4}-\d\d-\d\d[T ][\d:.]+(?:Z|[+-]\d\d:?\d\d)?"
    r"|\b\d{9,}(?:\.\d+)?\b|\b(?=[0-9a-f-]*\d)[0-9a-f]{8,}(?:-[0-9a-f]{4,})*\b"
    r"|(?:/private)?(?:/tmp|/var/folders)/[^\s\"']+",
    re.IGNORECASE,
)
"""What looks like an id, a time or a temporary folder. Most are new in every run."""
TOOK = re.compile(r"\d+(?:\.\d+)?(?= ?(?:ms|s|seconds)\b)")
"""How long something took. It says nothing about a change."""
type Steps = list[Data]


def text(value: object) -> str:
    """A value as one text, always written the same way."""
    return json.dumps(value, sort_keys=True, default=str)


def calm(value: object) -> str:
    """A value as one text, without what usually differs from run to run."""
    return NOISE.sub("…", text(value))


def moved(old: tuple[object, object], new: tuple[object, object]) -> bool:
    """Whether what looks like an id is the same in both runs of each version, and yet another one.

    Each version was played twice. Only a value that each repeats can come from the change.
    """
    runs = [NOISE.findall(text(x)) for x in (*old, *new)]
    if len({len(x) for x in runs}) != 1:
        return False
    return any(
        a == b and c == d and a != c and a[0] != "/" for a, b, c, d in zip(*runs, strict=True)
    )


def lines_moved(old: list[list[str]], new: list[list[str]]) -> tuple[list[str], list[str]]:
    """The log lines that only the new code writes each time, and those only the old one did."""

    def each(runs: list[list[str]]) -> dict[str, str]:
        told = [{TOOK.sub("…", x): x for x in run} for run in runs]
        return {k: x for k, x in told[0].items() if all(k in other for other in told)}

    def ever(runs: list[list[str]]) -> set[str]:
        return {TOOK.sub("…", x) for run in runs for x in run}

    was, now = each(old), each(new)
    return (
        [x for k, x in now.items() if k not in ever(old)],
        [x for k, x in was.items() if k not in ever(new)],
    )


def wavers(old: Iterable[str], new: Iterable[str]) -> bool:
    """Whether a difference is chance: the old code varies it too, and both came to the same once.

    What only the new code varies is a difference that the change made.
    """
    was = set(old)
    return len(was) > 1 and bool(was & set(new))


def there(route: Data) -> str:
    """What a walkthrough found when it looked afterwards."""
    return ", ".join(x["returned"] or "nothing" for x in route.get("looks", []))


def shaky(test: str, old: list[dict[str, Data]], new: list[dict[str, Data]]) -> list[str]:
    """What of a walkthrough's ending the old code itself varies from run to run."""
    runs = [[there(r[test]) for r in side if test in r] for side in (old, new)]
    return ["there"] if wavers(*runs) else []


def unsure(old: list[dict[str, Data]], new: list[dict[str, Data]]) -> list[str]:
    """The walkthroughs that end differently, where chance is not yet ruled out."""
    both = old[0].keys() & new[0].keys()
    apart = {t for t in both if there(old[0][t]) != there(new[0][t]) and not shaky(t, old, new)}
    return sorted({t.split("[")[0] for t in apart})


def doubtful(old: dict[str, Data], new: dict[str, Data], keys: Iterable[str]) -> list[str]:
    """The walkthroughs with any value, ending or log line that differs."""
    held = tuple(keys)

    def lines(route: Data) -> set[str]:
        return {TOOK.sub("…", x["what"]) for x in route.get("log", [])}

    def apart(was: Data, now: Data) -> bool:
        pairs = zip(was["outline"], now["outline"], strict=False)
        return (lines(was), there(was)) != (lines(now), there(now)) or any(
            text(a.get(k)) != text(b.get(k)) for a, b in pairs for k in held
        )

    return sorted({t.split("[")[0] for t in old.keys() & new.keys() if apart(old[t], new[t])})


def twice(ways: list[Data], first: tuple[Data, Data], second: tuple[Data, Data]) -> None:
    """Add to each route the log lines that differ in both runs of both versions."""
    for one in ways:
        test = one["test"]
        if one["varies"] or any(test not in side for side in (*first, *second)):
            continue
        runs = [[[x["what"] for x in r[test].get("log", [])] for r in side]
                for side in zip(first, second, strict=True)]  # fmt: skip
        added, gone = lines_moved(runs[0], runs[1])
        new = [x for x in added if x not in one["added"]]
        old = [x for x in gone if x not in one["gone"]]
        if new or old:
            one |= {"added": one["added"] + new, "gone": one["gone"] + old, "other": True}


def settle(ways: list[Data], runs: list[dict[str, Data]]) -> None:
    """Add to each route what all its runs say. They are of the old and the new code in turn."""
    twice(ways, (runs[0], runs[1]), (runs[-2], runs[-1]))
    for one in ways:
        one["shaky"] = shaky(one["test"], runs[::2], runs[1::2])

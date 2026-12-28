"""Holds each walkthrough of the old code against the same one of the new code.

Nothing here is written by anyone: it only lines up two recordings and names what is not the same.
"""

import json
from collections.abc import Iterator
from difflib import SequenceMatcher
from pathlib import PurePosixPath

from tellback.data import Data, is_table
from tellback.steady import calm, moved, there, wavers

type Lines = dict[str, set[int]]

HELD = ("got", "gave", "returned", "carried", "raised", "checks", "saved", "calls")
"""What two versions of one step are held against."""
ORDER = ("fails", "broken", "skipped", "differs", "inside", "new", "gone", "runs", "varies",
         "same", "unseen", "notrun")  # fmt: skip
"""How urgently a walkthrough wants a look."""
SAID = {"ends": "the answer", "result": "how the test ends", "there": "what is there afterwards"}
LINE = 90
EMPTY: Data = {"ends": "", "result": "not run", "why": "", "differs": "", "there": ""}


def told(route: Data | None) -> Data:
    """The few things about a route that a person compares."""
    if route is None:
        return EMPTY
    return {**{k: route.get(k, "") for k in ("ends", "result", "why", "differs")},
            "there": there(route)}  # fmt: skip


def short(value: object) -> str:
    """A value that no words were written for, small enough for one line."""
    if value is None or value == "":
        return ""
    if is_table(value) and set(value) <= {"$type"}:
        return str(value.get("$type", ""))
    return json.dumps(value, ensure_ascii=False, default=str)[:LINE]


def parts_of(step: Data) -> Iterator[Data]:
    """A step, the calls inside it, and the parts it asked."""
    yield step
    yield from step.get("inner", [])
    yield from step.get("asked", [])


def outline(step: Data, code: Data) -> Data:
    """The few things about one step that two versions are held against."""
    ran: Lines = {}
    for call in parts_of(step):
        ran.setdefault(call["file"], set()).update(call.get("ran", []))
    own = [step, *step.get("inner", [])]
    source = code.get(step["code"], {"start": 0, "text": ""})
    inside = [[x["fn"], ""] for x in step.get("inner", [])]
    asked = [[f"{x['station']}: {x['fn']}", x["returned"]] for x in step.get("asked", [])]
    kept = ("no", "station", "fn", "file", "says", "got", "carried")
    return {
        **{k: step[k] for k in kept},
        "gave": step.get("gave"),
        "returned": step["returned"] or short(step.get("gave")),
        "raised": step.get("raised", {}).get("says", ""),
        "checks": [[c["says"], c["yes"]] for call in own for c in call.get("checks", [])],
        "saved": step.get("state", {}),
        "calls": inside + asked,
        "ran": {file: sorted(lines) for file, lines in ran.items() if lines},
        "first": source["start"],
        "last": source["start"] + max(len(source["text"].splitlines()) - 1, 0),
    }


def different(was: Data, now: Data) -> list[str]:
    """The names of what is not the same in two versions of one step."""
    return [k for k in HELD if calm(was.get(k)) != calm(now.get(k))]


def align(
    was: list[Data], now: list[Data], again: tuple[list[Data], ...] | None = None
) -> list[Data]:
    """Line the steps of two versions up, and name what is different in each pair.

    `again` holds more runs, one of the old and one of the new code in turn. With them, a value
    that looks like an id counts when neither version varies it, and one that the old code varies
    by itself doesn't.
    """

    def names(steps: list[Data]) -> list[str]:
        return [f"{s['station']}|{s['fn']}" for s in steps]

    olds = [x for x in (again or ())[::2] if names(x) == names(was)]
    news = [x for x in (again or ())[1::2] if names(x) == names(now)]

    def chance(k: str, i: int, j: int) -> bool:
        return wavers((calm(x[i].get(k)) for x in (was, *olds)),
                      (calm(x[j].get(k)) for x in (now, *news)))  # fmt: skip

    def hidden(i: int, j: int) -> list[str]:
        return [
            k
            for k in HELD
            if olds
            and news
            and all(
                moved((was[i].get(k), a[i].get(k)), (now[j].get(k), b[j].get(k)))
                for a, b in zip(olds, news, strict=False)
            )
        ]

    rows: list[Data] = []
    match = SequenceMatcher(a=names(was), b=names(now), autojunk=False)
    for _, a, b, c, d in match.get_opcodes():
        same = b - a == d - c and names(was[a:b]) == names(now[c:d])
        if same:
            for i, j in zip(range(a, b), range(c, d), strict=True):
                what = [k for k in different(was[i], now[j]) if not chance(k, i, j)]
                what = what or hidden(i, j)
                is_ = "changed" if what else "same"
                rows.append({"is": is_, "was": i, "now": j, "what": what})
            continue
        rows += [{"is": "removed", "was": i, "now": None, "what": []} for i in range(a, b)]
        rows += [{"is": "added", "was": None, "now": j, "what": []} for j in range(c, d)]
    return rows


def mark(steps: list[Data], lines: Lines) -> int:
    """Say of each step whether it ran a changed line, and count those that did."""
    for step in steps:
        step["changed"] = {
            file: hit
            for file, ran in step["ran"].items()
            if (hit := sorted(lines.get(file, set()) & set(ran)))
        }
    return sum(bool(s["changed"]) for s in steps)


def routes(news: Data) -> dict[str, Data]:
    """Every route of a set of runs, by its test, with the outlines of its steps."""
    out: dict[str, Data] = {}
    for scenario in news["scenarios"]:
        for route in scenario["routes"]:
            steps = [outline(s, news["code"]) for s in route["steps"]]
            out[route["test"]] = {**route, "scenario": scenario["title"], "outline": steps}
    return out


def reasons(way: Data, rows: list[Data], touched: int, reads: list[str]) -> list[str]:
    """Why a walkthrough is worth a look, in a few words each."""
    was, now = way["was"], way["now"]
    out = [says for k, says in SAID.items() if was[k] != now[k] and k not in way.get("shaky", [])]
    if way["added"] or way["gone"]:
        out.append("log lines")
    for kind, one, more in (
        ("changed", "step differs", "steps differ"),
        ("added", "new step", "new steps"),
        ("removed", "step is gone", "steps are gone"),
    ):
        if many := sum(r["is"] == kind for r in rows):
            out.append(f"{many} {more if many > 1 else one}")
    if touched and not out:
        many = f"{touched} steps run" if touched > 1 else "1 step runs"
        out.append(f"{many} changed lines")
    return out + [f"reads {PurePosixPath(f).name}" for f in reads]


def status(way: Data, *, before: bool, after: bool, differs: bool, affected: bool) -> str:
    """One word for what a change did to a walkthrough."""
    was, now = way["was"]["result"], way["now"]["result"]
    if before and after and was != now and now in ("failed", "skipped"):
        return "fails" if now == "failed" else "skipped"
    if before != after:
        return "new" if after else "gone"
    if way["varies"]:
        return "varies"
    if "passed" not in (was, now) or way.get("unseen"):
        return "broken" if now == "failed" else "unseen" if now == "passed" else "notrun"
    if any(way["was"][k] != way["now"][k] for k in SAID if k not in way.get("shaky", [])):
        return "differs"
    return "inside" if differs else "runs" if affected else "same"


def reached(seen: Data, test: str) -> bool:
    """Whether the suite saw this test run a changed line, on the old or on the new code."""
    return any(
        case["hits"] for side in seen.get("sides", []) for case in side if case["id"] == test
    )


def ran(route: Data | None) -> bool:
    """Whether a test was played with this very code. It may have run none of the project's own."""
    return route is not None and (bool(route["steps"]) or not route["old"])


def unseen(old: Data | None, new: Data | None) -> Data:
    """What is known of a test that no route was made of."""
    if new and new["steps"]:  # it needs somebody to type, so the two aren't held together
        old = new = None
    out: Data = {"was": told(old), "now": told(new), "added": [], "gone": [], "varies": False}
    return {**out, "unseen": True}


def walk(test: str, old: Data | None, new: Data | None, way: Data | None, more: Data) -> Data:
    """One walkthrough: the old steps beside the new, and what the change did to it."""
    one: Data = new or old or {}
    removed, added = more["lines"]
    before: list[Data] = old["outline"] if old else []
    after: list[Data] = new["outline"] if new else []
    mark(before, removed)
    touched = mark(after, added)
    rows = align(before, after, more["again"])
    reads = sorted(more["reads"].get(test, []))
    facts = way or unseen(old, new)
    moved = any(r["is"] != "same" for r in rows)
    other = bool(way and way["other"]) or moved
    affected = bool(touched or reads or any(s["changed"] for s in before) or more["hit"])
    word = status(facts, before=ran(old), after=ran(new), differs=other, affected=affected)
    quiet = word in ("same", "unseen", "notrun")
    out = {
        "test": test,
        "title": one["title"],
        "scenario": one["scenario"],
        "kind": one.get("kind", ""),
        "status": word,
        "why": [] if quiet else reasons(facts, rows, touched, reads),
        "was": facts["was"],
        "now": facts["now"],
        "added": facts["added"],
        "gone": facts["gone"],
        "shaky": facts.get("shaky", []),
        "touched": touched,
        "steps": len(after),
    }
    return {**out, "rows": [] if quiet else rows, "before": [] if quiet else before,
            "after": [] if quiet else after}  # fmt: skip


def walks(
    ways: list[Data], old: Data, new: Data, lines: tuple[Lines, Lines], seen: Data
) -> list[Data]:
    """Every walkthrough, with what the change did to it. The ones to look at come first."""
    was, now = routes(old), routes(new)
    by = {w["test"]: w for w in ways}
    second = [routes(x) for x in seen.get("again", ())]
    out: list[Data] = []
    for test in [*now, *(t for t in was if t not in now)]:
        steps = [r[test]["outline"] for r in second if test in r]
        again = tuple(steps) if len(steps) > 1 else None
        more = {"lines": lines, "reads": seen.get("reads", {}), "hit": reached(seen, test),
                "again": again}  # fmt: skip
        out.append(walk(test, was.get(test), now.get(test), by.get(test), more))
    return sorted(out, key=lambda w: ORDER.index(w["status"]))

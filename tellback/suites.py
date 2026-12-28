"""Runs both versions' own tests for a review, as fast as that stays honest.

The two run side by side. The old commit doesn't change, so its result is kept and used again, as
long as the new code's tests end as they did then. Anything around the code can change a test too.
"""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

from tellback.data import Data
from tellback.evidence import collect, key, recall, remember
from tellback.live import Live

AGAIN = "Running again on its own, since a test failed while both ran"


class Versions(NamedTuple):
    """The two versions of a review, and how one of them is opened."""

    root: Path
    base: str
    old: Path
    new: Path
    live: Callable[[Path, str], Live]


def kept(versions: Versions, live: Live) -> Path:
    """Where the old code's suite is kept, under a name of all that it depends on."""
    lists = live.story.reader.text(".tellback/languages.toml")
    named = key([str(versions.root), versions.base, lists])
    return live.kept.with_name(f"suite-{named}.json")


def failed(batch: Data) -> bool:
    """Whether any test of a run failed."""
    return any(r["result"] == "failed" for r in batch["runs"])


def apart(kept: Data, now: Data) -> bool:
    """Whether a kept result can't stand for today: a test ends another way, or some are missing."""
    was = {r["test"]: r["result"] for r in kept["runs"]}
    return not now["complete"] or any(was.get(r["test"], r["result"]) != r["result"]
                                      for r in now["runs"])  # fmt: skip


def side_by_side(versions: Versions, say: Callable[[str], None]) -> Data:
    """Run both at once. Tests that fail like that may only have been crowded out."""
    sides = {"base": (versions.old, "Base suite"), "head": (versions.new, "Head suite")}
    opened = {name: versions.live(root, says) for name, (root, says) in sides.items()}
    with ThreadPoolExecutor(max_workers=2) as both:
        running = {name: both.submit(collect, live) for name, live in opened.items()}
        out: Data = {name: run.result() for name, run in running.items()}
    for name, (root, says) in sides.items():
        if failed(out[name]):
            say(f"{says}: {AGAIN}")
            first = {r["test"] for r in out[name]["runs"] if r["result"] == "failed"}
            out[name] = collect(versions.live(root, says))
            passed = {r["test"] for r in out[name]["runs"] if r["result"] == "passed"}
            out[name]["unsteady"] = sorted(first & passed)
    return out


def run_both(
    versions: Versions,
    say: Callable[[str], None],
    extra: Path | None,
    *,
    quick: bool,
    fresh: bool,
) -> Data:
    """Both suites, and a reviewer's own file on the new code. A quick look runs neither."""
    if quick:
        none: Data = {"complete": False, "suite": [], "runs": []}
        out: Data = {"base": none, "head": none}
        if extra:
            out["probe"] = collect(versions.live(versions.new, "Reviewer"), extra)
        return out
    then = versions.live(versions.old, "Base suite")
    file = kept(versions, then)
    if not fresh and (had := recall(file)):
        say(f"Base suite: unchanged since {had['when']}, so it isn't run again")
        out = {"base": had, "head": collect(versions.live(versions.new, "Head suite"))}
        if apart(had, out["head"]):
            say("Base suite: Running after all, since a test ends another way than it did then")
            out["base"] = collect(then)
    else:
        say("Base suite: Running the old code's tests")
        out = side_by_side(versions, say)
        remember(file, out["base"])
    if extra:
        out["probe"] = collect(versions.live(versions.new, "Reviewer"), extra)
    return out

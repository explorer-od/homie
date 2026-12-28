"""Runs tests that somebody chose in a review, on both versions, and says how each one ended.

Only results and times are kept. What a test printed may hold a secret, so it isn't.
"""

from pathlib import Path

from tellback.checkout import copy
from tellback.data import Data
from tellback.review import Review

MOST_RUN = 50
"""How many tests one press may start."""


def rerun(review: Review, tests: list[str], *, walk: bool = False) -> tuple[Data, str]:
    """Run these tests on the old code and on the new. A version without one leaves it out.

    A walkthrough is the same test on both, as the review compared it. Any other test runs as
    each version has it, as the two suites did.
    """
    old = copy(review.root, review.base, review.folder / "old")
    review.borrow(old)
    if walk:
        review.lent(old)
    out: Data = {name: {} for name in tests}
    for side, root, says in (("base", old, "Old code"), ("head", review.new, "New code")):
        live = review.live(root, says)
        here = {t["id"] for t in live.story.tests}
        chosen: dict[str, list[str]] = {}
        for name in tests:
            if name.split("[")[0] in here:
                chosen.setdefault(Path(name.split("::")[0]).suffix, []).append(name)
        for suffix, names in chosen.items():
            for run in live.reach(names, suffix=suffix):
                ended = {"status": run["result"], "seconds": run["took"]}
                out.setdefault(run["test"], {})[side] = ended
    return out, said(out, tests)


def said(ran: Data, tests: list[str]) -> str:
    """One line on how the new code did."""
    ends = [ran[name].get("head", {}).get("status") for name in tests]
    many = f"Ran {len(tests)} test{'s' if len(tests) > 1 else ''}"
    if failed := ends.count("failed"):
        return f"{many}: the new code failed {failed}."
    if other := len(ends) - ends.count("passed"):
        return f"{many}: {other} did not run to a pass on the new code."
    return f"{many}: all passed on the new code."

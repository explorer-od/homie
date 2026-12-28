"""Puts the big picture beside the news of a checkout: the plan, the tests, how to rerun it."""

import platform
import time
from functools import lru_cache
from pathlib import Path

from tellback.catalogue import catalogue
from tellback.data import Data
from tellback.kit import dressed
from tellback.layout import layout
from tellback.live import Live, version
from tellback.plans import lists, plans
from tellback.reader import git
from tellback.story import Story


@lru_cache(maxsize=4)
def tests_of(story: Story) -> Data:
    """What the tests of one reading rest on. It stays the same until the code is read again."""
    rules = [r for x in story.stations.values() for r in x["rules"]]
    return catalogue(story.reader, rules, story.tests)


def overview(live: Live, project: Path | None = None) -> Data:
    """Everything a page shows. The history is read where the project is, not in a copy of it."""
    told, root = live.news(), live.root
    found = tests_of(live.story)
    order, wrong = layout(root)
    drawn, amiss = dressed(root, [*told["areas"], *told["stations"]])
    now = {
        **version(root),
        "branch": git(project or root, "rev-parse", "--abbrev-ref", "HEAD").strip(),
        "python": platform.python_version(),
        "when": time.strftime("%d %b %Y, %H:%M"),
    }
    return {
        **told,
        **drawn,
        "problems": [*told["problems"], *wrong, *amiss, *lists(root)[1]],
        "plans": plans(live.story.reader, {r["id"] for r in found["rules"]}, project or root),
        "catalogue": found,
        "layout": order,
        "source": now,
    }

"""Finds the step at which one route leaves the first route of its scenario."""

import re
from typing import Any

from tellback.data import Data, is_list, is_table


def differs(a: Data, b: Data) -> bool:
    """Whether two routes part here. The part that waits for all the others is left out."""
    if a["main"] and b["main"] and a["code"] == b["code"]:
        return False

    def shape(step: Data) -> list[Any]:
        gave = step.get("gave")
        words = [v for v in (gave if is_list(gave) else [gave]) if isinstance(v, bool)]
        plain = (
            {
                k: v
                for k, v in gave.items()
                if isinstance(v, bool | str) and not re.search(r"\d", str(v))
            }
            if is_table(gave)
            else {}
        )
        return [
            step["code"],
            "raised" in step,
            [c["yes"] for c in step["checks"]],
            words,
            plain,
        ]

    return shape(a) != shape(b)


def fork(routes: list[Data]) -> None:
    """Note for each route which one it is compared with, and where the two part."""
    bases: dict[str, int] = {}
    for number, route in enumerate(routes):
        if not route["steps"]:
            continue
        route["base"] = bases.setdefault("", number)
        if route["base"] == number:
            continue
        way = routes[route["base"]]["steps"]
        pairs = zip(way, route["steps"], strict=False)
        same = next(
            (i for i, (a, b) in enumerate(pairs) if differs(a, b)),
            min(len(way), len(route["steps"])) - 1,
        )
        route["leaves"] = min(same, len(way) - 1)

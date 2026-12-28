"""Turns recorded calls into visits, one for each part they went to, and visits into steps."""

from collections.abc import Callable, Iterator
from typing import Any

from tellback.data import Data
from tellback.parts import Parts

SMALL = 4
"""A visit that ran no more lines than this and asked nobody is a helper, not a step."""


class Way:
    """How one run went through the parts of a project."""

    def __init__(self, parts: Parts) -> None:
        self.parts, self.types = parts, parts.types

    def visits(self, calls: list[Data]) -> list[Data]:
        """Calls that stay inside one station are one visit."""
        at: dict[int, Data] = {}
        roots: list[Any] = []
        for call in calls:
            place = self.parts.station(call["file"])
            above = at.get(call["parent"])
            if above and above["station"] == place:
                above["calls"].append(call)
                at[call["n"]] = above
                continue
            visit = {"station": place, "calls": [call], "inside": [], "by": above}
            at[call["n"]] = visit
            (above["inside"] if above else roots).append(visit)
        return roots

    def keeps(self, visit: Data) -> str:
        """Whether this visit itself saves or sends something."""
        for what in ("saves", "sends"):
            kind = self.types.get(what, {})
            if any(
                c["file"] in kind.get("files", []) and c["fn"].split(".")[-1] in kind["names"]
                for c in visit["calls"]
            ):
                return what
        return ""

    def matters(self, visit: Data) -> bool:
        """It saves, sends or breaks something, so it is never folded away."""
        return (
            bool(self.keeps(visit))
            or "raised" in visit["calls"][0]
            or any(map(self.matters, visit["inside"]))
        )

    def small(self, visit: Data) -> bool:
        """Whether a visit did so little that it is only a helper."""
        return len({n for c in visit["calls"] for n in c["ran"]}) <= SMALL and not self.matters(
            visit
        )

    def through(self, visits: list[Data], keeper: Data) -> Iterator[Data]:
        """These visits. Where the keeper does nothing but hand a question on, what it asked."""
        for visit in visits:
            on = [x for x in visit["inside"] if not self.small(x)]
            if visit["station"] == keeper["station"] and self.small(visit) and on:
                yield from on
            else:
                yield visit

    def requests(self, roots: list[Data], holds: Callable[[object], bool]) -> list[Data]:
        """The calls of the test that bring a message in. Without one: what goes through most."""
        came = [r for r in roots
                if any(holds(c["args"]) for v in self.all(r) for c in v["calls"])]  # fmt: skip
        return came or [max(roots, key=lambda r: len({v["station"] for v in self.all(r)}))]

    def steps(self, roots: list[Data], requests: list[Data]) -> list[Data]:
        """The visits that are steps: what is asked by the part that asks most others."""
        above: set[int] = set()
        keepers: list[Data] = []
        for request in requests:
            whole = list(enumerate(self.all(request)))
            # Where two ask equally many, it is the inner one: the outer one only let it in.
            most = max(whole, key=lambda v: (len({x["station"] for x in v[1]["inside"]}), v[0]))
            at: Data | None = most[1]
            keepers.append(most[1])
            while at:
                above.add(id(at))
                at = at["by"]
        keeper = keepers[-1]
        out: list[Data] = []

        def walk(visit: Data, depth: int, root: int, by: Data | None = None) -> None:
            main = id(visit) in above
            step: Data = {
                "visit": visit,
                "by": by,
                "asked": [],
                "helpers": [],
                "main": main,
                "keeper": any(visit is k for k in keepers),
                "depth": depth,
                "root": root,
            }
            out.append(step)
            for inner in self.through(visit["inside"], keeper):
                if self.small(inner):
                    step["helpers"].append(inner)
                elif main or self.matters(inner):
                    walk(inner, 0 if main else depth + 1, root, visit)
                else:
                    step["asked"].append(inner)

        for number, root in enumerate(roots):
            only = (
                len(root["inside"]) == 1
                and len({n for c in root["calls"] for n in c["ran"]}) <= SMALL
                and not self.keeps(root)
            )
            # A part that only hands the question on is no step.
            walk(root["inside"][0] if only else root, 0, number)
        return out

    def all(self, visit: Data) -> Iterator[Data]:
        """A visit and everything inside it."""
        yield visit
        for inner in visit["inside"]:
            yield from self.all(inner)

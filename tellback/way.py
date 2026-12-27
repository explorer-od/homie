"""Turns recorded calls into visits, one for each part they went to, and visits into steps."""

from collections.abc import Iterator

from tellback.parts import Parts

SMALL = 4
"""A visit that ran no more lines than this and asked nobody is a helper, not a step."""


class Way:
    """How one run went through the parts of a project."""

    def __init__(self, parts: Parts) -> None:
        self.parts, self.types = parts, parts.types

    def visits(self, calls: list[dict]) -> list[dict]:
        """Calls that stay inside one station are one visit."""
        at: dict[int, dict] = {}
        roots = []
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

    def keeps(self, visit: dict) -> str:
        """Whether this visit itself saves or sends something."""
        for what in ("saves", "sends"):
            kind = self.types.get(what, {})
            if any(
                c["file"] in kind.get("files", []) and c["fn"].split(".")[-1] in kind["names"]
                for c in visit["calls"]
            ):
                return what
        return ""

    def matters(self, visit: dict) -> bool:
        """It saves, sends or breaks something, so it is never folded away."""
        return (
            bool(self.keeps(visit))
            or "raised" in visit["calls"][0]
            or any(map(self.matters, visit["inside"]))
        )

    def small(self, visit: dict) -> bool:
        """Whether a visit did so little that it is only a helper."""
        return len({n for c in visit["calls"] for n in c["ran"]}) <= SMALL and not self.matters(
            visit
        )

    def through(self, visits: list[dict], keeper: dict) -> Iterator[dict]:
        """These visits. Where the keeper does nothing but hand a question on, what it asked."""
        for visit in visits:
            on = [x for x in visit["inside"] if not self.small(x)]
            if visit["station"] == keeper["station"] and self.small(visit) and on:
                yield from on
            else:
                yield visit

    def request(self, roots: list[dict]) -> dict:
        """The call of the test that goes through most of the project: the request itself."""
        return max(roots, key=lambda r: len({v["station"] for v in self.all(r)}))

    def steps(self, roots: list[dict]) -> list[dict]:
        """The visits that are steps: what is asked by the part that asks most others."""
        whole = list(enumerate(self.all(self.request(roots))))
        # Where two ask equally many, it is the inner one: the outer one only let the request in.
        keeper = max(whole, key=lambda v: (len({x["station"] for x in v[1]["inside"]}), v[0]))[1]
        above, at = set(), keeper
        while at:
            above.add(id(at))
            at = at["by"]
        out: list[dict] = []

        def walk(visit: dict, depth: int, by: dict | None = None) -> None:
            main = id(visit) in above
            step = {
                "visit": visit,
                "by": by,
                "asked": [],
                "helpers": [],
                "main": main,
                "keeper": visit is keeper,
                "depth": depth,
            }
            out.append(step)
            for inner in self.through(visit["inside"], keeper):
                if self.small(inner):
                    step["helpers"].append(inner)
                elif main or self.matters(inner):
                    walk(inner, 0 if main else depth + 1, visit)
                else:
                    step["asked"].append(inner)

        for root in roots:
            only = (
                len(root["inside"]) == 1
                and len({n for c in root["calls"] for n in c["ran"]}) <= SMALL
                and not self.keeps(root)
            )
            walk(
                root["inside"][0] if only else root, 0
            )  # a part that only hands the question on is no step
        return out

    def all(self, visit: dict) -> Iterator[dict]:
        """A visit and everything inside it."""
        yield visit
        for inner in visit["inside"]:
            yield from self.all(inner)

"""Compares what was wanted, what was said and what is really there, and says where they differ."""

from collections.abc import Iterator

from tellback.data import SHORT, Data, leaves
from tellback.values import find


def nothing(run: Data) -> str:
    """Why there are no steps of a test to show."""
    if run["result"] == "passed":
        return f"{run['test']}: passed, and ran none of the project's code"
    return f"{run['test']}: {run['result']} before it began. {run['why']}"


class Claims:
    """What .tellback/types.toml says about answers and changes, held against a run."""

    def __init__(self, types: Data) -> None:
        self.types, self.claims = types, types.get("claims", {})

    def differs(self, answer: Data, steps: list[Data], looks: list[Data]) -> str:
        """Where the answer says one thing, and what the test found afterwards another."""
        by = self.claims.get("made_by", [])
        calls = [c for x in steps for c in (x, *x["inner"])]
        made = [c for c in calls if c["fn"].split(".")[-1] in by]
        value = find(made[-1]["got"], self.claims["value"]) if made else None
        if not looks or value is None:
            return ""
        value, status = str(value), find(answer, "status")
        there = any(str(v) == value for x in looks for _, v in leaves(x.get("gave")))
        removes = self.types.get("saves", {}).get("removes", [])
        gone = made[-1]["fn"].split(".")[-1] in removes
        if "raised" in answer or status in self.claims["unchanged"]:
            return f"It says that nothing was kept, but “{value}” is there." if there else ""
        if status in self.claims["changed"] and there == gone:
            return f"It says that it is done, but “{value}” is {'still' if gone else 'not'} there."
        return ""

    def borrowed(self, file: str, doc: dict[str, str], routes: list[Data]) -> Iterator[str]:
        """A person's words that hold a value from a run. They would stay when the run changes."""
        names = self.types.get("logs", {}).get("private", [])
        seen = [r["sent"] + [x["got"] for x in r["steps"]] for r in routes]
        found = {v for n, v in leaves(seen) if n in names and isinstance(v, str)}
        words = [(file, k, doc.get(k, "")) for k in ("title",)]
        words += [(r["test"], "title", r["title"]) for r in routes]
        for where, what, text in dict.fromkeys(words):
            for value in sorted(v for v in found if len(v) >= SHORT and v.lower() in text.lower()):
                yield (
                    f"{where}: its {what} holds “{value}”, which comes from the run. "
                    "Name the field in braces instead"
                )

    def findings(self, scenarios: list[Data]) -> Iterator[Data]:
        """What a person should look at first."""
        for number, one in enumerate(scenarios):
            now = [(i, r) for i, r in enumerate(one["routes"]) if not r["old"]]
            for i, r in now:
                where = {"scenario": number, "route": i}
                if r["result"] != "passed":
                    says = f"The test {r['result']}. {r['why']}".strip()
                    yield {**where, "kind": "failed", "says": says}
                elif r["differs"]:
                    yield {**where, "kind": "differs", "says": r["differs"]}

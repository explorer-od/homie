"""Compares what was wanted, what was said and what is really there, and says where they differ."""

import re
from collections.abc import Iterator

from tellback.data import SHORT, leaves
from tellback.values import find, opened


class Claims:
    """What .tellback/types.toml says about answers and changes, held against a run."""

    def __init__(self, types: dict) -> None:
        self.types, self.claims = types, types.get("claims", {})

    def effect(self, calls: list[dict]) -> str:
        """What a change really did, by the answer of the function that made it."""
        for c in calls:
            told = self.types.get("effects", {}).get(c["fn"].split(".")[-1])
            if told and "raised" not in c:
                return told["yes"] if find(opened(c.get("result")), told["field"]) else told["no"]
        return ""

    def differs(self, answer: dict, steps: list[dict], looks: list[dict]) -> str:
        """Where the answer says one thing, and what the test found afterwards another."""
        by = self.claims.get("made_by", [])
        calls = [c for x in steps for c in (x, *x["inner"])]
        made = [c for c in calls if c["fn"].split(".")[-1] in by]
        value = find(made[-1]["got"], self.claims["value"]) if made else None
        if not looks or value is None:
            return ""
        value, status = str(value), find(answer, "status")
        doubt = self.claims.get("unsure", "$.")
        if any(re.search(doubt, str(v)) for _, v in leaves(answer)):
            return ""  # it doesn't claim anything
        there = any(str(v) == value for x in looks for _, v in leaves(x.get("gave")))
        removes = self.types.get("saves", {}).get("removes", [])
        gone = made[-1]["fn"].split(".")[-1] in removes
        if "raised" in answer or status in self.claims["unchanged"]:
            return f"It says that nothing was kept, but “{value}” is there." if there else ""
        if status in self.claims["changed"] and there == gone:
            return f"It says that it is done, but “{value}” is {'still' if gone else 'not'} there."
        return ""

    def borrowed(self, file: str, doc: dict[str, str], routes: list[dict]) -> Iterator[str]:
        """A person's words that hold a value from a run. They would stay when the run changes."""
        names = self.types.get("logs", {}).get("private", [])
        seen = [r["sent"] + [x["got"] for x in r["steps"]] for r in routes]
        found = {v for n, v in leaves(seen) if n in names and isinstance(v, str)}
        words = [(file, k, doc.get(k, "")) for k in ("title", "who", "wish", "starts")]
        words += [(r["test"], "title", r["title"]) for r in routes]
        for where, what, text in dict.fromkeys(words):
            for value in sorted(v for v in found if len(v) >= SHORT and v.lower() in text.lower()):
                yield (
                    f"{where}: its {what} holds “{value}”, which comes from the run. "
                    "Name the field in braces instead"
                )

    def findings(self, scenarios: list[dict]) -> Iterator[dict]:
        """What a person should look at first."""
        settings = self.types.get("settings", {})
        for number, one in enumerate(scenarios):
            now = [(i, r) for i, r in enumerate(one["routes"]) if not r["old"]]
            for i, r in now:
                where = {"scenario": number, "route": i}
                if r["result"] != "passed":
                    says = f"The test {r['result']}. {r['why']}".strip()
                    yield {**where, "kind": "failed", "says": says}
                elif r["differs"]:
                    yield {**where, "kind": "differs", "says": r["differs"]}
            kept = [r for _, r in now if any(x["keeps"] for x in r["steps"])]
            real = [r for r in kept if not settings.get(r["setting"], {}).get("stand_in")]
            if kept and not any(r["result"] == "passed" for r in real):
                says = "No passing test shows that anything is really kept."
                yield {"scenario": number, "route": now[0][0], "kind": "pretend", "says": says}


def starts(doc: dict[str, str], sent: list) -> str:
    """What was sent in this run, in the person's sentence. A run may have sent nothing."""
    said = doc.get("starts", "")
    if any(find(sent, name) is None for name in re.findall(r"\{(\w+)\}", said)):
        return "Nothing was sent in this run"
    return re.sub(r"\{(\w+)\}", lambda m: str(find(sent, m[1])), said)

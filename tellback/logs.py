"""Reads what the program wrote to its own log, and finds what the log leaves out."""

import re
from typing import Any

from tellback.data import SHORT, Data, leaves
from tellback.parts import Parts


def is_words(value: object) -> bool:
    """Whether a value is something that a person said. A number or a code isn't."""
    text = str(value)
    coded = " " not in text and re.search(r"\d", text)
    return len(text) >= SHORT and not coded and bool(re.search(r"[^\W\d]", text))


class Logs:
    """The log of a run. Tellback adds no line to it."""

    def __init__(self, parts: Parts) -> None:
        self.parts, self.types, self.stations = parts, parts.types, parts.stations
        self.warnings: list[str] = []

    def own(self, call: Data) -> bool:
        """Whether this is the log at work, writing its lines in a thread of its own."""
        name = self.types.get("logs", {}).get("written_by", "").split(".")[0]
        return bool(name) and call["fn"].split(".")[0] == name

    def lines(self, calls: list[Data], steps: list[Data]) -> list[Data]:
        """The lines that the program itself wrote to its log, and the step that wrote each."""
        where: dict[int, int] = {n: x["n"] for x in steps for n in x["calls"]}
        above: dict[int, int | None] = {c["n"]: c["parent"] for c in calls}
        out: list[Any] = []
        for c in calls:
            under = self.chain(c["n"], above, where)
            step = under[0] if under else 0
            out += [
                {"at": round(1000 * x["at"], 2), "step": step, "what": x["line"], "under": under}
                for x in c["log"]
            ]
        return sorted(out, key=lambda x: x["at"])

    @staticmethod
    def chain(call: int | None, above: dict[int, int | None], where: dict[int, int]) -> list[int]:
        """The steps that a call is part of, from its own up to the first."""
        out: list[Any] = []
        while call is not None:
            out += [where[call]] if call in where and where[call] not in out else []
            call = above.get(call)
        return out

    def watched(self, title: str, calls: list[Data], steps: list[Data], log: list[Data]) -> None:
        """Mark each save and failure that no log line tells of, and private words in the log.

        A save is told by a line that whoever asked for it writes afterwards. A failure is told by
        any later line of the same request.
        """
        rules = self.types.get("logs", {})
        by_no = {x["n"]: x for x in steps}
        where: dict[int, int] = {n: x["n"] for x in steps for n in x["calls"]}
        above: dict[int, int | None] = {c["n"]: c["parent"] for c in calls}
        for step in steps:
            chain = set(self.chain(step["calls"][0], above, where))
            deepest = "raised" in step and not any(
                "raised" in x and x["depth"] > step["depth"] for x in steps[step["n"] :]
            )
            what = "failed" if deepest else step["keeps"]
            after = [x["under"][: None if deepest else 1] for x in log if x["at"] >= step["at"]]
            told = any(chain & set(under) for under in after)
            step["unlogged"] = what if what in rules.get("needed", []) and not told else ""
            if step["unlogged"]:
                name = self.stations[step["station"]]["name"]
                self.warnings.append(f"{title}: {name} {what}, and no log line tells of it")
        private = {
            str(v)
            for x in steps
            for n, v in leaves(x["got"])
            if n in rules.get("private", []) and is_words(v)
        }
        for x in log:
            if any(re.search(rf"(?<![\w.]){re.escape(w)}(?![\w.])", x["what"]) for w in private):
                x["private"] = True
                name = by_no[x["step"]]["no"] if x["step"] in by_no else "?"
                self.warnings.append(f"{title}: a log line at step {name} holds a private value")

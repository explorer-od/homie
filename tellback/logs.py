"""Puts everything that happened in order, and finds what the program's own log leaves out."""

import re
from collections.abc import Callable

from tellback.data import SHORT, leaves
from tellback.parts import Parts
from tellback.values import Words


def is_words(value: object) -> bool:
    """Whether a value is something that a person said. A number or a code isn't."""
    text = str(value)
    coded = " " not in text and re.search(r"\d", text)
    return len(text) >= SHORT and not coded and bool(re.search(r"[^\W\d]", text))


class Logs:
    """The log of a run: what the program wrote, and what Tellback saw."""

    def __init__(self, parts: Parts, words: Words, says: Callable[[str, str], str]) -> None:
        self.parts, self.types, self.stations = parts, parts.types, parts.stations
        self.words, self.says = words, says
        self.warnings: list[str] = []

    def lines(self, calls: list[dict], steps: list[dict]) -> list[dict]:
        """Everything that happened, in order: the program's own lines, and Tellback's record."""
        own = self.types.get("audits", {})
        where = {n: x["n"] for x in steps for n in x["calls"]}
        entries = {x["at"] for x in steps}
        out = []
        for c in calls:
            name, at = c["fn"].split(".")[-1], round(1000 * c["at"], 2)
            line = {"at": at, "step": where.get(c["n"], 0)}
            line |= {
                "station": self.parts.station(c["file"]),
                "stand_in": self.words.stand_in(c["fn"]),
            }
            kind = "step" if at in entries and line["step"] else "call"
            if "raised" in c:
                result = c["raised"]["says"]
            else:
                empty = "" if c.get("result") is None else "a value"
                result = self.words.short(c.get("result")) or empty
            what = self.says(c["file"], c["fn"]) or name.strip("_").replace("_", " ")
            out.append({**line, "kind": kind, "what": what, "result": result, "bad": "raised" in c})
            if c["file"] in own.get("files", []) and name in own.get("names", []):
                out.append({**line, "kind": "own", "what": self.words.said(own["says"], c["args"])})
            out += [
                {**line, "at": round(1000 * x["at"], 2), "kind": "log", "what": x["line"]}
                for x in c["log"]
            ]
        return sorted(out, key=lambda x: x["at"])

    def watched(self, title: str, steps: list[dict], log: list[dict]) -> None:
        """Mark each save and failure that no log line tells of, and private words in the log."""
        rules = self.types.get("logs", {})
        lines = [x for x in log if x["kind"] == "log"]
        by_no = {x["n"]: x for x in steps}
        for step in steps:
            chain, at = {step["n"]}, step
            while at and at["by"]:
                asked = [x for x in steps[: at["n"] - 1] if x["code"] == at["by"]["code"]]
                at = asked[-1] if asked else None
                chain |= {at["n"]} if at else set()
            deepest = "raised" in step and not any(
                "raised" in x and x["depth"] > step["depth"] for x in steps[step["n"] :]
            )
            what = "failed" if deepest else step["keeps"]
            told = any(x["step"] in chain and x["at"] >= step["at"] for x in lines)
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
        for x in lines:
            if any(word in x["what"] for word in private):
                x["private"] = True
                name = by_no[x["step"]]["no"] if x["step"] in by_no else "?"
                self.warnings.append(f"{title}: a log line at step {name} holds a private value")

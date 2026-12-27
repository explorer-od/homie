"""The machines and departments: hand-written sentences, joined with what the code and the recorded runs show."""

from docs.walkthrough.make.names import joined, numbers
from docs.walkthrough.make.repo import Repo, words

LONGEST_LIST = 4


class Machines:
    """Knows which machine a call belongs to, and who calls whom."""

    def __init__(self, repo: Repo, parts: dict[str, dict], runs: list[dict]) -> None:
        """Take the map of the code and the recorded runs."""
        self.repo, self.parts, self.runs = repo, parts, runs
        self.words, self.names = words("machines"), words("names")
        for kind in ("departments", "machines"):
            self.words[kind] = joined(self.names, self.words[kind], kind)
        self.owners: dict[str, str] = {}
        for machine in self.words["machines"]:
            for file in machine["files"]:
                found = [x for x in machine["classes"] if f"c:{file}#{x}" in parts]
                self.owners |= {f"{file}:{name}": machine["id"] for name in found}
                if not found:
                    self.owners[file] = machine["id"]

    def make(self) -> dict[str, object]:
        """Everything the picture of all machines shows."""
        machines = [self._machine(x) for x in self.words["machines"]]
        own: dict[str, str] = {}
        for machine in machines:
            for key in machine["inside"]:
                if self.parts[key]["kind"] == "module":
                    own.setdefault(str(self.parts[key]["file"]), machine["id"])
        calls = self._recorded()
        calls += self._written({(c["from"], c["to"], c["fn"]) for c in calls})
        return {
            "machines": machines,
            "depts": self.words["departments"],
            "numbers": numbers(self.names, self.parts, own),
            "calls": calls,
            "own": own,
        }

    def of(self, call: dict) -> str | None:
        """The machine a recorded call happens in."""
        file = call["at"].rsplit(":", 1)[0]
        named = self.owners.get(f"{file}:{call['fn'].split('.')[0]}")
        return named or self.owners.get(file) or self.words["files"].get(file)

    def _machine(self, given: dict) -> dict:
        made = {k: v for k, v in given.items() if k not in {"classes", "files"}}
        limits = []
        for limit in given["limits"]:
            place = self.repo.place(
                limit["file"], limit["find"], f"{given['name']}: {limit['says']}"
            )
            limits.append({"says": limit["says"], "kind": limit["kind"], **place})
        inside = [key for key in given["inside"] if key in self.parts]
        for key in sorted(set(given["inside"]) - set(inside)):
            self.repo.stale.append(f"{given['name']}: its part {key} is gone")
        return {**made, "limits": limits, "inside": inside}

    def _recorded(self) -> list[dict]:
        """Every kind of call between two machines, with one example."""
        found: dict[tuple[str, str, str], dict] = {}
        for run in self.runs:
            for number, call in enumerate(run["calls"]):
                to = self.of(call)
                caller = self._caller(run["calls"], call)
                if caller is None and to == "runtime":
                    caller = "web"
                if to is None or caller is None or to == caller:
                    continue
                key = (caller, to, call["fn"])
                entry = found.setdefault(
                    key, {"at": call["at"], "eg": [run["id"], number], "n": 0, "gives": {}}
                )
                entry["n"] += 1
                kind = (
                    "error " + call["raised"]["type"]
                    if "raised" in call
                    else _kind(call.get("result"))
                )
                entry["gives"][kind] = entry["gives"].get(kind, 0) + 1
        out = []
        for (caller, to, name), entry in sorted(found.items()):
            file, line = entry["at"].rsplit(":", 1)
            gives = sorted(entry["gives"], key=lambda x, g=entry["gives"]: -g[x])[:LONGEST_LIST]
            more = {
                "file": file,
                "line": int(line),
                "eg": entry["eg"],
                "n": entry["n"],
                "gives": gives,
            }
            out.append(
                {"from": caller, "to": to, "fn": name, "sig": self._signature(file, name), **more}
            )
        return out

    def _caller(self, calls: list[dict], call: dict) -> str | None:
        """The machine above a call, past helpers that belong to none."""
        parent = call["parent"]
        while parent is not None:
            if machine := self.of(calls[parent]):
                return machine
            parent = calls[parent]["parent"]
        return None

    def _signature(self, file: str, name: str) -> str:
        part = self.parts.get(f"d:{file}#{name}")
        if part is None:
            return ""
        taken = [f"{a['n']}: {a['t']}" if a["t"] else a["n"] for a in part.get("args", [])]
        return f"({', '.join(taken)})" + (f" -> {part['gives']}" if part.get("gives") else "")

    def _written(self, seen: set[tuple[str, str, str]]) -> list[dict]:
        """Connections that no recorded run can show."""
        out = []
        for given in self.words["connections"]:
            if (given["from"], given["to"], given["fn"]) in seen:
                continue
            note = f"the connection {given['from']} to {given['to']}"
            place = self.repo.place(given["file"], given["find"], note)
            if "stale" not in place:
                kept = {k: given[k] for k in ("from", "to", "fn", "gives", "seen")}
                out.append(
                    {**kept, "sig": self._signature(given["at"], given["fn"]), **place, "n": 0}
                )
        return out


def _kind(value: object) -> str:
    """What sort of thing a call gave back, in a word."""
    if value is None:
        return "None"
    if isinstance(value, dict):
        for name, shown in (
            ("$type", value.get("$type")),
            ("$item", "Item"),
            ("$ability", "Ability"),
        ):
            if name in value:
                return str(shown)
        return str(value.get("$object", "dict"))
    if isinstance(value, list):
        return f"list of {_kind(value[0])}" if value else "empty list"
    return type(value).__name__

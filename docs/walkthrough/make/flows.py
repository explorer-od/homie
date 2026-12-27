"""How the machines work together, from the recorded runs: the routes through homie, and the job loop."""

from collections.abc import Callable

from docs.walkthrough.make.job_steps import job_steps
from docs.walkthrough.make.machines import Machines
from docs.walkthrough.make.repo import words


def _under(calls: list[dict], top: dict, name: str) -> list[dict]:
    """The calls of one name that happen somewhere inside another call."""
    by = {call["n"]: call for call in calls}

    def inside(call: dict) -> bool:
        parent = call["parent"]
        while parent in by:
            if parent == top["n"]:
                return True
            parent = by[parent]["parent"]
        return False

    return [call for call in calls if call["fn"] == name and inside(call)]


def _first(calls: list[dict], fits: Callable[[str], bool]) -> dict | None:
    return next((call for call in calls if fits(call["fn"])), None)


class Flows:
    """Turns recorded runs into routes through homie."""

    def __init__(self, machines: Machines, runs: list[dict], routes: list[dict]) -> None:
        """Keep the runs by name."""
        self.machines, self.parts = machines, machines.parts
        self.runs = {run["id"]: run for run in [*runs, *routes]}
        self.words = words("flows")

    def _node(self, call: dict) -> str | None:
        """The part of the code a call belongs to."""
        file, name = call["at"].split(":")[0], call["fn"].replace(".<locals>", "")
        for key in (f"d:{file}#{name}", f"d:{file}#{name.rsplit('.', 1)[0]}"):
            if key in self.parts:
                return key
        return None

    def edges(self, *names: str) -> list[list[object]]:
        """Who calls whom, each pair once, in the order it happens."""
        out: list[list[object]] = []
        seen: set[tuple[str, str]] = set()
        for name in names:
            calls = self.runs[name]["calls"]
            for call in calls:
                to, parent = self.machines.of(call), call["parent"]
                caller = self.machines.of(calls[parent]) if parent is not None else "web"
                if to and caller and to != caller and (caller, to) not in seen:
                    seen.add((caller, to))
                    spoken = call["fn"].split(".")[-1].replace(">", "")
                    out.append([caller, to, spoken, self._node(call), call["n"]])
        return out

    def _start(self) -> list[list[object]]:
        out = []
        for caller, to, place, says in self.words["start"]:
            name = place.split("#")[1].split(".")[-1]
            node = next((k for k in (f"c:{place}", f"d:{place}") if k in self.parts), None)
            out.append([caller, to, name, node, 0, says])
        return out

    def ways(self) -> list[dict]:
        """The seven routes through homie."""
        out = []
        for way in self.words["ways"]:
            edges = self.edges(*way["runs"]) if way["runs"] else self._start()
            out.append({**way, "edges": edges})
        return out

    # ---- the job loop

    def jobs(self) -> list[dict]:
        """The recorded jobs, round by round."""
        found = [self._job(self.runs[name]) for name in self.words["jobs"]]
        return [{**job, "steps": job_steps(job)} for job in found]

    def _job(self, run: dict) -> dict:
        calls = run["calls"]
        burst = _first(calls, lambda name: name.endswith("Engine.burst"))
        hold = _first(calls, lambda name: name == "Budget.reserve")
        settle = _first(calls, lambda name: name == "Budget.settle")
        plan = _first(calls, lambda name: name == "Planner.plan")
        args, says = burst["args"] if burst else {}, run["input"]
        return {
            "id": run["id"],
            "title": run["title"],
            "says": says.get("says", ""),
            "at": says.get("at", ""),
            "hold": hold and hold.get("result"),
            "stopped": bool(hold) and not hold.get("result"),
            "goal": args.get("goal"),
            "max_rounds": args.get("max_rounds"),
            "deadline_s": args.get("deadline_s"),
            "turns": self._turns(run, burst) if burst else [],
            "raised": burst and burst.get("raised"),
            "burst": burst and burst.get("result"),
            "settle": settle and {x: settle["args"].get(x) for x in ("cost", "seconds")},
            "log": run["developer_log"],
            "sent": (run["result"].get("sent") or [None])[-1],
            "plan": plan and plan.get("result", {}).get("kind"),
            "changes": [change for change in run["changes"] if change["where"] == "entries"],
        }

    def _turns(self, run: dict, burst: dict) -> list[dict]:
        """What the script asked for in each round, and what homie made of it."""
        asked = iter(_under(run["calls"], burst, "Jobs._perform"))
        out: list[dict] = []
        for turn in run["engine_script"][: (burst.get("result") or {}).get("rounds") or 0]:
            if isinstance(turn, str):
                out.append({"say": turn, "calls": []})
                continue
            done = [
                self._asked(run["calls"], one, *what)
                for what, one in zip(turn, asked, strict=False)
            ]
            out.append({"calls": done})
        return out

    @staticmethod
    def _asked(calls: list[dict], call: dict, ability: str, value: str) -> dict:
        gate = next(iter(_under(calls, call, "Gate.decide")), None)
        ran = next(iter(_under(calls, call, "Runner.run")), None)
        result = call.get("result") or {}
        done = ran and ran.get("result")
        kept = ("status", "reason", "lines", "added", "receipt_id")
        return {
            "ability": ability,
            "value": value,
            "verdict": gate and gate["result"]["verdict"],
            "reason": gate and gate["result"]["reason"],
            "ran": bool(ran),
            "result": {x: done.get(x) for x in kept} if done else None,
            "status": result.get("status"),
            "detail": result.get("detail"),
            "calls": [call["n"], gate and gate["n"], ran and ran["n"]],
        }

"""How the machines work together, from the recorded runs: the ways through the plant, and the job loop."""

from collections.abc import Callable

from docs.walkthrough.make.machines import Machines

JOBS = (
    "engine-two",
    "engine-limit",
    "shop-ask",
    "shop-yes",
    "shop-no",
    "tool-unclear",
    "invented-ability",
    "outside-orders",
    "engine-down",
    "engine-money",
)
START = [
    (
        "installer",
        "installer",
        "harness/app/settings.py#load_settings",
        "reads every setting, and stops homie if one is wrong",
    ),
    (
        "dispatcher",
        "vault",
        "harness/adapters/sqlcipher/store.py#SqlCipherStore",
        "opens the folder with one locked file for each home",
    ),
    ("dispatcher", "keeper", "harness/records/service.py#RecordsService", "is put together"),
    ("dispatcher", "doorkeeper", "harness/front_door/door.py#FrontDoor", "is put together"),
    (
        "dispatcher",
        "dispatcher",
        "harness/app/runtime.py#HomieRuntime.check_master_key",
        "stops homie if the main key does not open the locked files",
    ),
    ("dispatcher", "librarian", "harness/registry/registry.py#Registry", "is put together"),
    ("dispatcher", "officer", "harness/gate/gate.py#Gate", "is put together"),
    ("dispatcher", "interpreter", "harness/planner/planner.py#Planner", "is put together"),
    ("dispatcher", "undoclerk", "harness/app/undo_notes.py#UndoNotes", "is put together"),
    ("dispatcher", "operator", "harness/runner/runner.py#Runner", "is put together"),
    (
        "dispatcher",
        "cases",
        "harness/runner/jobs.py#Jobs",
        "gets every part that a job works through",
    ),
    ("dispatcher", "desk", "harness/app/desk.py#Desk", "is put together"),
    (
        "dispatcher",
        "receptionist",
        "harness/app/runtime.py#HomieRuntime.web_app",
        "opens the web door, and from then on homie waits for messages",
    ),
]
"""The order in which homie puts itself together, read from the code by hand."""


WAYS = [
    (
        "start",
        "Start-up",
        "homie reads its settings, opens the locked files, puts its machines together and opens the web door. After "
        "that it only waits: nothing goes round while nobody speaks.",
        (),
    ),
    (
        "request",
        "A request",
        "“Shampoo is over”. A known phrase takes the short, straight way. No AI is asked.",
        ("good",),
    ),
    (
        "job",
        "The AI job loop",
        "A sentence no skill knows goes to the job line. The AI engine picks one action at a time, and each one passes "
        "the gate.",
        ("engine-two",),
    ),
    (
        "yes",
        "An approval",
        "Something would leave the home. The job stops, a phone is asked, and only its yes starts the job again.",
        ("shop-ask", "shop-phone", "shop-yes"),
    ),
    (
        "undo",
        "An undo",
        "“Undo” takes back the last thing this patch added, within ten minutes.",
        ("undo",),
    ),
    (
        "grow",
        "Adding a patch and a skill",
        "The owner makes a code, the patch trades it for a key, and a skill is installed and switched on.",
        ("issue-code", "pair-bathroom", "hello-bathroom", "install-item", "switch-on"),
    ),
    (
        "fail",
        "A failure",
        "The disk is full. Nothing is changed, and the patch hears that it didn't work.",
        ("disk-full",),
    ),
]
"""The ways through the plant, each with the recorded runs it is read from."""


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
    """Turns recorded runs into ways through the plant."""

    def __init__(self, machines: Machines, runs: list[dict], routes: list[dict]) -> None:
        """Keep the runs by name."""
        self.machines, self.parts = machines, machines.parts
        self.runs = {run["id"]: run for run in [*runs, *routes]}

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
                caller = self.machines.of(calls[parent]) if parent is not None else "receptionist"
                if to and caller and to != caller and (caller, to) not in seen:
                    seen.add((caller, to))
                    spoken = call["fn"].split(".")[-1].replace(">", "")
                    out.append([caller, to, spoken, self._node(call), call["n"]])
        return out

    def _start(self) -> list[list[object]]:
        out = []
        for caller, to, place, says in START:
            name = place.split("#")[1].split(".")[-1]
            node = next((k for k in (f"c:{place}", f"d:{place}") if k in self.parts), None)
            out.append([caller, to, name, node, 0, says])
        return out

    def ways(self) -> list[dict]:
        """The seven ways through the plant."""
        out = []
        for name, title, what, runs in WAYS:
            edges = self.edges(*runs) if runs else self._start()
            out.append(
                {
                    "id": name,
                    "name": title,
                    "what": what,
                    "from": ", ".join(runs) or "code",
                    "edges": edges,
                }
            )
        return out

    # ---- the job loop

    def jobs(self) -> list[dict]:
        """The recorded jobs, round by round."""
        return [self._job(self.runs[name]) for name in JOBS]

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

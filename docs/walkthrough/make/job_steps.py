"""One recorded AI job, stop by stop: what goes into the loop, what each round does, and how it ends."""

from docs.walkthrough.make.steps import TOLD, card, cut, did

MACHINE_OF = {"phone": "desk", "settle": "budget"}
"""The stops whose machine has another name than the stop."""
ENDS = {
    "finished": "The engine has said the answer",
    "limit": "A limit was reached",
    "waiting": "It waits for a person",
    "failed": "The engine broke",
}
SAID_NO = "the person said no"


def _wish(call: dict) -> str:
    return f"{call['ability']}, “{cut(call['value'], 20)}”" if call["value"] else call["ability"]


class Job:
    """One recorded job, as steps. `job` is what `flows.py` read from the recording."""

    def __init__(self, job: dict) -> None:
        """Take the job, and work out how it ended."""
        self.job, self.out, self.goal = job, [], job["goal"]
        self.past = (job["goal"] or {}).get("past") or []
        self.status = (job["burst"] or {}).get("status", "finished")
        self.status = "limit" if job["stopped"] else "failed" if job["raised"] else self.status

    def add(
        self, stop: str, title: str, got: dict, rows: list[list], gives: dict, **more: object
    ) -> None:
        """Keep one stop."""
        text, key = TOLD[title][0].format(**more.pop("fill", {})), title
        machine = MACHINE_OF.get(stop, stop)
        kept = {"id": stop, "who": machine, "title": text, "by": key, "got": got, "did": rows}
        self.out.append({**kept, "gives": gives, "round": 0, "ok": True, **more})

    def steps(self) -> list[dict]:
        """All stops, up to where this job ended or waits."""
        if self.past:
            self._answered()
        else:
            self._start()
        self._reserve()
        if self.goal:
            self._offers()
            self._rounds()
        if self.job["raised"]:
            self._broken()
        if self.status == "waiting":
            self._asks()
        if not self.job["stopped"]:
            self._settle()
        self._answer()
        return self.out

    def _start(self) -> None:
        says, at = self.job["says"], self.job["at"]
        got = card("a request", [("words", says), ("from", f"the {at} patch")], {"text": says})
        gives = card("a job", [("to", "the job service"), ("words", says)], {"text": says})
        self.add("planner", "job.start", got, [did("job.fits", ok=False)], gives, ok=False)

    def _answered(self) -> None:
        step = self.past[0]
        outcome, wish = step["outcome"], f"{step['ability_id']}, “{step['value']}”"
        no, status = outcome["detail"] == SAID_NO, outcome["status"]
        got = card("a question", [("homie asks", wish)], step)
        gives = card("an answer", [("said", "no" if no else "yes")], {"yes": not no})
        rows = [did("job.once"), did("job.changed")]
        self.add("phone", "job.no" if no else "job.yes", got, rows, gives, ok=not no)
        title = {"done": "job.exact", "uncertain": "job.unclear"}.get(status, "job.notdone")
        rows = [did("job.runs", ok=status != "refused"), did("job.knows", status != "uncertain")]
        told = [("status", status), ("reply", cut(outcome["detail"], 60))]
        what = card(
            "what was approved", [("ability", step["ability_id"]), ("value", step["value"])], step
        )
        gives = card("what happened", told, outcome)
        self.add("runner", title, what, rows, gives, ok=status == "done")

    def _reserve(self) -> None:
        hold, stopped = self.job["hold"], self.job["stopped"]
        rows = [did("job.room", not stopped), did("job.first", None if stopped else True)]
        gives = card("a stop", [("why", "limit")], {"hold": None})
        if hold:
            most = [
                ("money, at most", hold["cost"]),
                ("time, at most", f"{hold['seconds']} seconds"),
            ]
            gives = card("a share", most, hold)
        got = card("a job", [("spent so far", "0")], {})
        self.add(
            "budget", "job.empty" if stopped else "job.reserve", got, rows, gives, ok=not stopped
        )

    def _offers(self) -> None:
        offers = self.goal["offers"]
        rows = [did("job.on"), did("job.parts"), did("job.noundo")]
        names = [(o["ability_id"], cut(o["description"], 46)) for o in offers]
        got = card("a question", [("home and patch", self.job["at"] or "the same as before")], {})
        gives = card("the abilities on offer", names, offers)
        self.add("registry", "job.offers", got, rows, gives, fill={"count": len(offers)})

    # ---- the rounds

    def _rounds(self) -> None:
        known = {offer["ability_id"] for offer in self.goal["offers"]}
        last = ", ".join(f"{s['ability_id']}: {s['outcome']['status']}" for s in self.past)
        for number, turn in enumerate(self.job["turns"], 1):
            self._engine(number, turn, last or "nothing yet")
            for call in turn["calls"]:
                self._wished(number, call, offered=call["ability"] in known)
            last = ", ".join(f"{c['ability']}: {c['status']}" for c in turn["calls"]) or last

    def _engine(self, number: int, turn: dict, last: str) -> None:
        rows = [("request", self.goal["text"]), ("so far", last)]
        got = card("what it is given", [*rows, ("abilities", len(self.goal["offers"]))], self.goal)
        calls, note = turn["calls"], TOLD["job.script"][0]
        acts = [did("job.reads"), did("job.names")]
        what = f"{len(calls)} actions" if len(calls) > 1 else "one action"
        more = {"round": number, "note": note, "fill": {"round": number, "what": what}}
        if turn.get("say"):
            gives = card("the answer", [("says", turn["say"])], {"text": turn["say"]})
            return self.add("engine", "job.answers", got, acts, gives, **more)
        wishes = [{"ability": call["ability"], "value": call["value"]} for call in calls]
        shown = [(call["ability"], call["value"] or "nothing") for call in calls]
        gives = card(
            "names of abilities" if len(calls) > 1 else "the name of an ability", shown, wishes
        )
        return self.add("engine", "job.picks", got, acts, gives, **more)

    def _wished(self, number: int, call: dict, *, offered: bool) -> None:
        told = [("asks for", call["ability"]), ("value", call["value"] or "nothing")]
        got = card("the name of an ability", told, call)
        rows, more = [did("job.repeat"), did("job.offered", offered)], {"round": number}
        if not offered:
            told = [("status", call["status"]), ("why", call["detail"] or "not available")]
            gives = card("a refusal", told, call)
            return self.add("jobs", "job.refuses", got, rows, gives, ok=False, **more)
        asks = card("a request to the gate", [("may it", _wish(call))], call)
        self.add("jobs", "job.checks", got, rows, asks, **more)
        if not call["verdict"]:
            return None
        verdict, reason = call["verdict"], str(call["reason"]).replace("_", " ")
        rows = [did("gate.on"), did("gate.kind", verdict != "no")]
        rows.append(did("job.asks", verdict == "yes" if verdict != "no" else None))
        gives = card("a decision", [("verdict", verdict), ("reason", reason)], call)
        self.add("gate", f"gate.{verdict}", asks, rows, gives, ok=verdict == "yes", **more)
        if verdict == "yes":
            self._ran(number, call)
        return None

    def _ran(self, number: int, call: dict) -> None:
        status = call["status"]
        title = {"done": "job.fresh", "uncertain": "job.unclear"}.get(status, "job.fails")
        rows = [did("do.fresh"), did("job.runs", status == "done")]
        told = [("status", status), ("detail", cut(call["detail"], 60) or "nothing more")]
        gives = card("what happened", told, {k: call[k] for k in ("status", "detail", "result")})
        got = card("a yes", [("for", _wish(call))], call)
        self.add("runner", title, got, rows, gives, ok=status == "done", round=number)

    # ---- how it ends

    def _broken(self) -> None:
        raised = self.job["raised"]
        got = card("what it is given", [("request", self.goal["text"])], self.goal)
        gives = card("an error", [("type", raised["type"]), ("says", raised["message"])], raised)
        self.add(
            "engine", "job.down", got, [did("job.replies", ok=False)], gives, ok=False, round=1
        )

    def _asks(self) -> None:
        wishes = self.job["turns"][-1]["calls"]
        got = card("a question", [("may it", "; ".join(_wish(call) for call in wishes))], wishes)
        gives = card(
            "a question for the phone", [("waits", "one hour"), ("then", "it counts as no")], {}
        )
        rows, last = [did("job.saved"), did("job.words")], len(self.job["turns"])
        self.add("phone", "job.waits", got, rows, gives, round=last)

    def _settle(self) -> None:
        turns, most = len(self.job["turns"]), self.job["max_rounds"]
        over = self.status == "limit" and turns >= most
        why = [("because", ENDS[self.status]), ("rounds", f"{turns} of {most}")]
        used = self.job["settle"] or {}
        bill = [("cost", used.get("cost", 0)), ("seconds", used.get("seconds", 0))]
        got, gives = card("how the loop ended", why, self.job["burst"]), card("a bill", bill, used)
        title, ok = "job.six" if over else "job.settle", self.status not in {"failed", "limit"}
        self.add("settle", title, got, [did("job.counts")], gives, ok=ok, round=turns)

    def _answer(self) -> None:
        sent = self.job["sent"] or {}
        rows = [did("job.own"), did("job.engine", self.status == "finished")]
        got = card("how the job stands", [("status", self.status)], self.job["burst"])
        told = [
            ("says", sent.get("spoken")),
            ("status", sent.get("status")),
            ("light", sent.get("signal")),
        ]
        ok = sent.get("signal") != "error"
        self.add(
            "answers",
            "job.build",
            got,
            rows,
            card("an answer", told, sent),
            ok=ok,
            round=len(self.job["turns"]),
        )


def job_steps(job: dict) -> list[dict]:
    """The stops of one recorded job."""
    return Job(job).steps()

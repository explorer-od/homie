"""One recorded request, machine by machine: what each one got, did and passed on.

Every sentence comes from `told` in `words/steps.json`, picked by what the recording shows. The values are the
recorded ones.
"""

import json

from docs.walkthrough.make.repo import words

ROWS, LONGEST_WORDS = 3, 26
PARTS = {"mic": "microphone"}
REFUSED = {401: "unauthorized", 429: "rate_limited", 503: "unavailable"}
LIGHTS = {"ok": "green", "ask": "amber", "error": "red"}
MACHINE_OF = {
    "say": "patch",
    "receive": "web",
    "door": "door",
    "check": "contracts",
    "dispatch": "runtime",
    "shelf": "registry",
    "words": "planner",
    "catch": "runtime",
    "gate": "gate",
    "note": "undo",
    "do": "runner",
    "record": "records",
    "store": "store",
    "sentence": "answers",
    "fit": "delivery",
    "send": "web",
}
"""The machine that does each step."""
TOLD: dict[str, list] = words("steps")["told"]


def cut(text: object, longest: int = LONGEST_WORDS) -> str:
    """The text, shortened to fit a card."""
    text = str(text or "")
    return text if len(text) <= longest else text[: longest - 1] + "…"


def short(text: str, longest: int = 8) -> str:
    """The first letters of a long number."""
    return f"{text[:longest]}…" if text else "none"


def card(what: str, rows: list[tuple[str, object]], full: object, mark: int = 0) -> dict:
    """A value on its way: what it is, a few of its fields, and the whole of it. One row is marked as the point."""
    return {
        "what": what,
        "rows": [[a, str(b)] for a, b in rows if b not in (None, "")],
        "full": full,
        "mark": mark,
    }


def did(key: str, ok: bool | None = True, **fill: object) -> list:  # noqa: FBT001, FBT002
    """One thing that was done. None means that it was not reached."""
    return [TOLD[key][0].format(**fill), ok, key]


def named(parts: list[str]) -> str:
    """The parts of a patch in words."""
    return ", ".join(PARTS.get(part, part) for part in parts)


def light(answer: dict) -> str:
    """The light an answer asks for."""
    return LIGHTS.get(answer["signal"], "off")


class Request:
    """One recorded request, as steps."""

    def __init__(self, run: dict) -> None:
        """Take the recording, and look up what the steps are made from."""
        self.run, self.out = run, []
        self.sent = (run["result"].get("sent") or [None])[-1]
        self.http = run["result"].get("http") or 0
        self.door = self.call("FrontDoor.verify", last=True)
        self.who = self.door.get("result") or {}
        self.at = self.who.get("label") or run["input"].get("at", "bathroom")
        read = self.call("_read_object")
        self.raw = json.loads(read["args"]["raw"]) if read else run["input"].get("message") or {}
        self.raw = self.raw or {"request_id": "b-1", "text": run["input"].get("says", "")}
        self.gate = self.call("Gate.decide").get("result") or {}
        self.ran = self.call("Runner.run")

    def call(self, name: str, *, last: bool = False) -> dict:
        """The first recorded call of a function, or an empty one."""
        found = [call for call in self.run["calls"] if call["fn"] == name]
        return found[-1 if last else 0] if found else {}

    def add(self, step: str, title: str, op: dict, rows: list[list], **more: object) -> None:
        """Keep one step."""
        text, _, key = did(title)
        kept = {"id": step, "who": MACHINE_OF[step], "title": text, "by": key, "op": op}
        self.out.append({**kept, "did": rows, "ok": True, **more})

    def steps(self) -> list[dict]:
        """All steps, up to where this request ended."""
        self._say()
        self._receive()
        if self.door:
            self._door()
        if self.http < 400 and self.call("_read_object"):  # noqa: PLR2004
            self._check()
        if self.call("HomieRuntime.handle_request"):
            self._dispatch()
        if self.call("Planner.plan"):
            self._shelf()
            self._words()
        if self.gate:
            self._gate()
        if self.call("UndoNotes.note"):
            self._note()
        if self.ran:
            self._do()
        self._keep()
        if self.call("phrase_answer"):
            self._sentence()
        if self.call("deliver"):
            self._fit()
        self._send()
        return self.out

    # ---- coming in

    def _message(self) -> dict:
        rows = [
            ("words", cut(self.raw.get("text") or "(empty)", 22)),
            ("number", self.raw.get("request_id")),
            ("language", self.raw.get("language", "(missing)")),
        ]
        return card("a message", rows, self.raw)

    def _keyed(self) -> dict:
        message, key = self._message(), self.door.get("args", {}).get("token", "")
        full = {"authorization": f"Bearer {key}", "message": self.raw}
        return card("a message", [("key", key), *message["rows"][:2]], full)

    def _say(self) -> None:
        text = self.raw.get("text") or self.run["input"].get("says", "")
        voice = card(
            "your voice",
            [("you say", cut(text, 24)), ("at", f"the {self.at} patch")],
            {"say": text, "at": self.at},
        )
        rows = [did("say.record", None), did("say.words", None), did("say.send", None)]
        op = {"k": "turn", "a": "sound", "tool": "speech port", "b": cut(text, 18)}
        note = TOLD["say.note"][0]
        self.add("say", "say.title", op, rows, got=voice, gives=self._keyed(), planned=1, note=note)

    def _receive(self) -> None:
        args = self.door.get("args", {})
        gives = card(
            "the key", [("key", args.get("token")), ("comes from", args.get("source"))], args
        )
        op = {"k": "lift", "a": f"key {args.get('token', '')}", "b": "to the front door"}
        rows = [did("receive.key"), did("receive.first")]
        self.add("receive", "receive.title", op, rows, got=self._keyed(), gives=gives)

    def _door(self) -> None:
        args, raised = self.door["args"], self.door.get("raised", {})
        digest = short(self.call("FrontDoor._lookup").get("args", {}).get("candidate", ""), 6)
        got = card("the key", [("key", args["token"]), ("comes from", args["source"])], args)
        op = {
            "k": "compare",
            "from": f"key {args['token']}",
            "a": f"digest {digest}",
            "tool": "SHA-256",
        }
        if not raised:
            who = self.who
            rows = [
                ("home", who["home_id"]),
                ("patch", who["label"]),
                ("it has", named(who["parts"])),
            ]
            found = [did("door.digest"), did("door.found"), did("door.patch")]
            op |= {"b": f"{self.at} {digest}", "ok": True}
            gives = card("who is calling", rows, who, 1)
            return self.add("door", "door.known", op, found, got=got, gives=gives)
        title, seen, tail = {
            "RateLimitedError": ("door.slowed", "not on the list", [did("door.count", wait=60)]),
            "FrontDoorUnavailableError": ("door.down", "list can't be read", []),
        }.get(raised["type"], ("door.unknown", "not on the list", []))
        look = did("door.list" if title == "door.down" else "door.found", ok=False)
        op |= {"b": seen, "ok": False}
        rows, gives = [did("door.digest"), look, *tail], self._refusal()
        return self.add("door", title, op, rows, got=got, gives=gives, ok=False)

    def _refusal(self) -> dict:
        body = self.run["result"].get("body", {})
        rows = [("status", self.http), ("says", REFUSED.get(self.http, ""))]
        return card("a refusal", rows, {"status": self.http, **body})

    def _check(self) -> None:
        asked = self.call("HomieRuntime.handle_request")
        rows = [did("check.json"), did("check.fields", ok=bool(asked))]
        fields = [
            ("number", bool(self.raw.get("request_id"))),
            ("words", bool(self.raw.get("text"))),
        ]
        fields.append(("language", bool(self.raw.get("language"))))
        op = {"k": "ticks", "items": [[a, b] if b else [f"no {a}", b] for a, b in fields]}
        got = {**self._message(), "full": {"raw": self.call("_read_object")["args"]["raw"]}}
        if asked:
            gives = {**self._message(), "what": "a request", "full": asked["args"]["request"]}
            return self.add("check", "check.title", op, rows, got=got, gives=gives)
        gives = self._answer(self.sent)
        return self.add("check", "check.bad", op, rows, got=got, gives=gives, ok=False)

    def _answer(self, answer: dict) -> dict:
        says = (
            ("says", cut(answer["spoken"])) if answer["spoken"] else ("shows", cut(answer["shown"]))
        )
        return card("an answer", [("status", answer["status"]), says], answer, 1)

    # ---- understanding

    def _dispatch(self) -> None:
        args, who = self.call("HomieRuntime.handle_request")["args"], self.who
        rows = [
            ("words", cut(self.raw["text"], 22)),
            ("home", who["home_id"]),
            ("patch", who["label"]),
        ]
        got = card("a request, and who sent it", rows, args)
        if not self.call("HomieRuntime._run_pipeline"):
            op = {"k": "ticks", "items": [["taking requests", False]]}
            rows, gives = [did("dispatch.open", ok=False)], self._answer(self.sent)
            return self.add(
                "dispatch", "dispatch.stopping", op, rows, got=got, gives=gives, ok=False
            )
        op = {"k": "ticks", "items": [["taking requests", True], ["may ask", True]]}
        rows = [did("dispatch.open"), did("dispatch.asks"), did("dispatch.net")]
        return self.add("dispatch", "dispatch.title", op, rows, got=got, gives=self._question())

    def _question(self) -> dict:
        who = self.who
        rows = [("home", who["home_id"]), ("it has", named(who["parts"]))]
        return card(
            "a question", rows, {"home_id": who["home_id"], "working_parts": who["parts"]}, 1
        )

    def _skills(self) -> list[str]:
        offered = self.call("Registry.offered_on").get("result") or []
        return [one["$item"].split("@")[0] for one in offered]

    def _shelf(self) -> None:
        skills = self._skills()
        on = same = parts = True
        if (
            not skills
        ):  # the registry switches a changed skill off at the moment it notices the change
            changed, lacks = bool(self.call("Registry.switch_off")), "mic" not in self.who["parts"]
            on = changed or lacks
            same = lacks if on else None
            parts = False if same else None
        op = {"k": "ticks", "items": [["on", on], ["file", same], ["parts", parts]]}
        rows = [did("shelf.on", on), did("shelf.file", same), did("shelf.parts", parts)]
        named_ = [("skill", skill) for skill in skills[:ROWS]] or [("skills", "none")]
        what = {0: "an empty list", 1: "one skill"}.get(len(skills), f"{len(skills)} skills")
        gives = card(what, named_, {"offered": skills})
        title = "shelf.title" if skills else "shelf.none"
        self.add("shelf", title, op, rows, got=self._question(), gives=gives, ok=bool(skills))

    def _words(self) -> None:
        call, text, skills = self.call("Planner.plan"), self.raw["text"], self._skills()
        rows = [("words", cut(text, 24)), ("skills", ", ".join(skills) or "none")]
        got = card("the words, and the skills on offer", rows, call["args"])
        plan, value = call.get("result") or {}, (call.get("result") or {}).get("value", "")
        op = {"k": "pick", "text": cut(text, 30), "part": "", "rest": text, "ok": False}
        if plan.get("kind") == "match":
            fits = bool(self.gate)
            rows = [did("words.tries"), did("words.one")]
            if value:
                rows += [did("words.takes", value=cut(value, 16)), did("words.fits", fits)]
            op |= {"part": cut(value, 14), "rest": text[len(value) :] if fits else "", "ok": fits}
            asks = [("do", plan["ability_id"]), ("with", cut(value, 18))]
            gives = card("a plan", asks, plan, 1) if fits else self._answer(self.sent)
            title = "words.match" if fits else "words.long"
            return self.add("words", title, op, rows, got=got, gives=gives, ok=fits)
        raised, question = call.get("raised"), plan.get("question", "")
        title, why, row = "words.none", "no phrase fits", did("words.one", ok=False)
        if raised:
            title, why, row = "words.broken", "not a phrase", did("words.reads", ok=False)
            op["text"] = "add (?P<entry>.+"
        elif plan["kind"] == "ask" and text.rstrip().endswith("?"):
            title, why, row = "words.question", "a question", did("words.order", ok=False)
        elif plan["kind"] == "ask":
            title, why = "words.two", "fits twice"
        rows = [("kind", plan.get("kind")), ("says", cut(question))]
        gives = card("a question back", rows, plan, 1)
        if raised:
            gives = card("an error", [("error", raised["type"]), ("where", "inside homie")], raised)
        self.add(
            "words",
            title,
            op | {"why": why},
            [did("words.tries"), row],
            got=got,
            gives=gives,
            ok=False,
        )
        return self._catch(gives, raised)

    def _catch(self, got: dict, raised: dict | None) -> None:
        if raised:
            op = {
                "k": "turn",
                "a": cut(raised["type"], 16),
                "tool": "caught",
                "b": "failed",
                "bad": True,
            }
            rows = [did("dispatch.net"), did("catch.fixed"), did("catch.log", ok=False)]
            gives = self._answer(self.sent)
            return self.add("catch", "catch.error", op, rows, got=got, gives=gives, ok=False)
        answer = self.call("deliver")["args"]["answer"]
        op = {"k": "turn", "a": got["rows"][0][1], "tool": "answer", "b": answer["status"]}
        rows, gives = [did("catch.skip"), did("catch.makes")], self._answer(answer)
        return self.add("catch", "catch.title", op, rows, got=got, gives=gives)

    # ---- allowing and doing

    def _plan(self) -> list[tuple[str, object]]:
        plan = self.call("Planner.plan")["result"]
        return [("do", plan["ability_id"]), ("with", cut(plan["value"], 18))]

    def _gate(self) -> None:
        gate, plan = self.gate, self.call("Planner.plan")["result"]
        verdict, private = gate["verdict"], gate["reason"] == "private"
        rows = [did("gate.on"), did("gate.kind", private or verdict != "no")]
        rows.append(did("gate.shared", not private if private or verdict != "no" else None))
        rows.append(did("gate.person", verdict == "yes" if verdict != "no" else None))
        op = {"k": "stamp", "a": plan["ability_id"], "b": verdict}
        op["tone"] = {"yes": "ok", "ask": "ask", "no": "bad"}[verdict]
        why = [("verdict", verdict), ("reason", gate["reason"].replace("_", " "))]
        gives = card("a decision", [*why, ("number", short(gate["decision_id"], 9))], gate)
        got = card("a plan", self._plan(), self.call("Gate.decide")["args"]["request"], 1)
        self.add("gate", f"gate.{verdict}", op, rows, got=got, gives=gives, ok=verdict == "yes")

    def _note(self) -> None:
        call = self.call("UndoNotes.note")
        raised, receipt = call.get("raised"), short(call["args"]["receipt"], 9)
        got = card(
            "what is about to happen", [("patch", self.at), ("receipt", receipt)], call["args"], 1
        )
        where = "the disk is full" if raised else f"notes of the {self.at}"
        op = {"k": "drop", "a": receipt, "b": where, "ok": not raised}
        gives = card(
            "a go-ahead", [("noted", "yes"), ("receipt", receipt)], {"noted": call.get("result")}
        )
        if raised:
            gives = card(
                "an error", [("error", raised["type"]), ("says", raised["message"])], raised
            )
        title, rows = "note.full" if raised else "note.title", [did("note.write", not raised)]
        self.add("note", title, op, rows, got=got, gives=gives, ok=not raised)

    def _do(self) -> None:
        gate, result = self.gate, self.ran.get("result") or {}
        refused = result.get("status") == "refused"
        yes, same = gate["verdict"] == "yes", result.get("reason") != "changed_item"
        rows = [did("do.same", same), did("do.exact", yes if same else None)]
        rows.append(did("do.fresh", not refused if yes and same else None))
        number = short(gate["decision_id"], 9)
        told = [("verdict", gate["verdict"]), ("number", number), *self._plan()[1:]]
        got = card("a decision, and the input", told, self.ran["args"], 1)
        why = "another version" if not same else "too old or used" if yes else "not a yes"
        op = {"k": "compare", "a": f"{gate['verdict']} {short(gate['decision_id'], 7)}", "tool": ""}
        op |= {"b": why if refused else "fresh, not used", "ok": not refused}
        if refused:
            reason = result["reason"].replace("_", " ")
            gives = card("a refusal", [("result", "refused"), ("reason", reason)], result, 1)
            return self.add("do", "do.refused", op, rows, got=got, gives=gives, ok=False)
        return self.add("do", "do.title", op, rows, got=got, gives=self._order()[1])

    def _order(self) -> tuple[str, dict]:
        """What the records service is asked for: its kind, and the card."""
        if add := self.call("RecordsService.add"):
            args = add["args"]
            rows = [("put", args["value"]), ("on the list", args["collection"])]
            return "add", card(
                "one thing to save", [*rows, ("receipt", short(args["receipt_id"], 9))], args
            )
        if back := self.call("RecordsService.undo"):
            args = back["args"]
            rows = [("take back", short(args["receipt_id"], 9)), ("from", args["collection"])]
            return "undo", card("one thing to take back", rows, args)
        args = self.call("RecordsService.read").get("args", {})
        return "read", card("a list to read", [("read", args.get("collection"))], args)

    # ---- keeping

    def _keep(self) -> None:
        if not self.ran or (self.ran.get("result") or {}).get("status") == "refused":
            return
        kind, order = self._order()
        if kind == "add":
            self._record_add(order)
            self._store_add(order)
        else:
            self._other(kind, order)

    def _record_add(self, order: dict) -> None:
        rows = [("entry", order["rows"][0][1]), ("log line", "collection.add")]
        op = {"k": "join", "a": order["rows"][0][1], "b": "+ time, + log line"}
        acts = [did("record.home"), did("record.time"), did("record.log")]
        gives = card("an entry with its log line", rows, order["full"])
        self.add("record", "record.add", op, acts, got=order, gives=gives)

    def _store_add(self, order: dict) -> None:
        call = self.call("RecordsService.add")
        raised, result, got = call.get("raised"), call.get("result") or {}, self.out[-1]["gives"]
        value = order["rows"][0][1]
        if raised:
            saved = any(c["where"] == "entries" for c in self.run["changes"])
            full = raised["type"] == "StorageFullError"
            title = "store.late" if saved else "store.full" if full else "store.busy"
            rows = [
                did("store.opens", saved or full),
                did("store.writes", saved if saved or full else None),
            ]
            rows += [did("store.answers", ok=False)] if saved else []
            where = (
                "saved, but too late"
                if saved
                else "the disk is full"
                if full
                else "the file is busy"
            )
            op = {"k": "drop", "a": value, "b": where, "ok": False}
            gives = card(
                "an error", [("error", raised["type"]), ("says", raised["message"])], raised
            )
            return self.add("store", title, op, rows, got=got, gives=gives, ok=False)
        noted = [
            ("added", "yes" if result["added"] else "no"),
            ("entry", result["entry_id"] or "none"),
        ]
        gives = card("what happened", noted, result)
        if result["added"]:
            op = {"k": "drop", "a": value, "b": f"the file of {self.who['home_id']}", "ok": True}
            rows = [did("store.receipt"), did("store.new"), did("store.both")]
            return self.add("store", "store.saved", op, rows, got=got, gives=gives)
        seen = not self.call("UndoNotes.note") or not self.call("UndoNotes.note").get("result")
        title = "store.gone" if not result["entry_id"] else "store.seen" if seen else "store.there"
        fresh = title == "store.there"
        rows = [did("store.receipt", fresh), *([did("store.new", ok=False)] if fresh else [])]
        op = {"k": "drop", "a": value, "b": "on the list already", "ok": False, "soft": True}
        op["b"] = {"store.gone": "undone before", "store.seen": "seen before"}.get(title, op["b"])
        rows.append(did("store.logline"))
        return self.add("store", title, op, rows, got=got, gives=gives)

    def _other(self, kind: str, order: dict) -> None:
        call = self.call(f"RecordsService.{kind}")
        result, listed = call.get("result"), kind == "read"
        rows = [did("record.home"), did("record.own" if listed else "record.window")]
        op = {
            "k": "send",
            "a": order["rows"][0][1] if order["rows"] else "the list",
            "b": "the store",
        }
        self.add("record", f"record.{kind}", op, rows, got=order, gives=order)
        if listed:
            values = [entry["value"] for entry in result]
            many = f"{len(values)} {'entry' if len(values) == 1 else 'entries'}"
            op = {"k": "join", "a": many, "b": cut(", ".join(values) or "nothing")}
            shown = [(str(n), cut(value, 20)) for n, value in enumerate(values[:ROWS], 1)]
            gives = card("the list", shown or [("entries", "none")], result)
            return self.add("store", "store.reads", op, [did("store.own")], got=order, gives=gives)
        back = bool(result and result["undone"])
        op = {
            "k": "drop",
            "a": "the entry",
            "b": "taken out" if back else "nothing to undo",
            "ok": back,
        }
        told = [("taken back", "yes" if back else "no"), ("reason", (result or {}).get("reason"))]
        gives, title = (
            card("what happened", told, result),
            "store.undone" if back else "store.nothing",
        )
        return self.add(
            "store", title, op, [did("store.has", back)], got=order, gives=gives, ok=back
        )

    # ---- answering

    def _sentence(self) -> None:
        call = self.call("phrase_answer")
        answer, result, value = call["result"], call["args"]["result"], call["args"]["value"]
        done = answer["status"] == "done"
        rows = [("result", result["status"]), ("reason", str(result["reason"]).replace("_", " "))]
        got = card("what happened", rows, result, 1)
        acts = [
            did("sentence.reply"),
            did("sentence.fill") if done else did("sentence.why", ok=False),
        ]
        op = {
            "k": "fill",
            "a": cut(value, 14) if done else "failed",
            "b": cut(answer["spoken"], 34),
        }
        title, gives = "sentence.done" if done else "sentence.failed", self._answer(answer)
        self.add("sentence", title, op, acts, got=got, gives=gives, ok=done)

    def _fit(self) -> None:
        call = self.call("deliver")
        full, fitted = call["args"]["answer"], call["result"]["patch_answer"]
        parts = [part for part in call["args"]["target"]["working_parts"] if part != "mic"]
        kept = [
            ("speech", "spoken", bool(fitted["spoken"]), bool(full["spoken"])),
            ("text", "shown", bool(fitted["shown"]), bool(full["shown"])),
            ("light", "signal", fitted["signal"] != "none", True),
        ]
        rows = [did("fit.parts", parts=named(parts))]
        keys = {"speech": "fit.speech", "text": "fit.text", "light": "fit.signal"}
        rows += [did(keys[name], on) for name, _, on, had in kept if had]
        op = {"k": "trim", "items": [[name, on] for name, _, on, had in kept if had]}
        title = "fit.title" if fitted["spoken"] or fitted["shown"] else "fit.light"
        got = self._answer(full)
        self.add("fit", title, op, rows, got=got, gives=self._fitted(fitted))

    def _fitted(self, answer: dict) -> dict:
        says = (
            ("says", cut(answer["spoken"])) if answer["spoken"] else ("shows", cut(answer["shown"]))
        )
        return card("a fitted answer", [says, ("light", light(answer))], answer)

    def _send(self) -> None:
        if self.http >= 400:  # noqa: PLR2004
            op = {"k": "send", "a": str(self.http), "b": f"the {self.at}"}
            gives = card(
                "you hear", [("words", "none"), ("the patch gets", self.http)], self.run["result"]
            )
            rows = [did("send.status")]
            return self.add(
                "send", "send.refused", op, rows, got=self._refusal(), gives=gives, ok=False
            )
        answer = self.sent
        op = {
            "k": "send",
            "a": cut(answer["spoken"] or answer["shown"] or f"{light(answer)} light"),
        }
        op["b"] = f"the {self.at}"
        heard = [
            ("you hear", cut(answer["spoken"] or "nothing")),
            ("you read", cut(answer["shown"])),
        ]
        gives = card("you hear", [*heard, ("you see", f"{light(answer)} light")], answer)
        got = self._fitted(answer)
        return self.add("send", "send.title", op, [did("send.asker")], got=got, gives=gives)


def steps(run: dict) -> list[dict]:
    """The steps of one recorded request."""
    return Request(run).steps()

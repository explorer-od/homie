"""Turns recorded tests into walkthroughs: what each part got, checked, did and passed on.

It keeps three things apart: the code, the recorded run, and the few lines a person wrote.
"""

import ast
import json
import re
from collections.abc import Iterator
from itertools import islice
from pathlib import Path

from tellback.claims import Claims, starts
from tellback.data import change, follow, leaves
from tellback.logs import Logs
from tellback.parts import Parts
from tellback.proof import Proof, table
from tellback.source import Source
from tellback.values import Words, find, first, labels, opened
from tellback.way import Way


class Story:
    """Tells recorded runs as scenarios, routes and steps."""

    def __init__(self, root: Path) -> None:
        self.parts = Parts(root)
        self.root, self.reader, self.types = root, self.parts.reader, self.parts.types
        self.stations, self.tests = self.parts.stations, self.parts.tests
        self.words = Words(self.types, self.parts.contracts)
        self.source = Source(self.reader)
        self.way = Way(self.parts)
        self.proof = Proof(self.reader, self.source)
        self.classes = self.reader.types()
        self.claims = Claims(self.types)
        self.problems: list[str] = []
        self.logs = Logs(self.parts, self.words, self.call)

    # ---- one step in words and values

    def checks(self, call: dict) -> Iterator[dict]:
        """Every "if" that ran, in the order it ran, and how it turned out."""
        source, ran = self.source.function(call["file"], call["fn"]), call["ran"]
        known, seen = {c["line"]: c for c in source["checks"]}, set()
        for i, line in enumerate(ran):
            if line not in known or line in seen:
                continue
            seen.add(line)
            check, after = (
                known[line],
                [n for n in ran[i + 1 :] if not line <= n <= known[line]["last"]],
            )
            yes = bool(after) and check["body"][0] <= after[0] <= check["body"][1]
            saw = call["saw"].get(str(line), {"order": 0, "values": {}})
            yield {
                "line": line,
                "order": saw["order"],
                "says": check["says"],
                "why": check["why"],
                "yes": yes,
                "then": check["then"] if yes else "",
                "saw": saw["values"],
            }

    def call(self, call: dict) -> dict:
        """One call: what it got, checked and gave."""
        source = self.source.function(call["file"], call["fn"])
        given = (
            {"raised": call["raised"]} if "raised" in call else {"gave": opened(call.get("result"))}
        )
        given["carried"] = self.words.brief(call)
        given["returned"] = (
            call["raised"]["says"] if "raised" in call else self.words.short(call.get("result"))
        )
        return {
            "at": round(1000 * call["at"], 2),
            "took": round(1000 * call.get("took", 0), 2),
            "gaps": call["gaps"],
            "stand_in": self.words.stand_in(call["fn"]),
            "fn": call["fn"],
            "file": call["file"],
            "line": call["line"],
            "says": source["says"],
            "got": opened(call["args"]),
            "ran": sorted(set(call["ran"])),
            "code": f"{call['file']}#{call['fn']}",
            "checks": list(self.checks(call)),
            **given,
            "in": self.words.parcel(self.words.main(call), call["fn"].split(".")[-1]),
            "out": {
                **self.words.parcel(call.get("result")),
                "stand_in": self.words.stand_in(call["fn"]),
            },
        }

    def step(self, found: dict) -> dict:
        """One step of a route, with everything the page shows about it."""
        visit = found["visit"]
        entry = visit["calls"][0]
        by = (
            next((c for c in found["by"]["calls"] if c["n"] == entry["parent"]), None)
            if found["by"]
            else None
        )
        state = {}
        for c in visit["calls"]:
            for name, was in c["was"].items():
                now = c.get("now", {}).get(name, was)
                if now != was:
                    state.setdefault(name, [was, now])[1] = now
        asked: dict[tuple[str, str], dict] = {}
        for inner in found["asked"] + found["helpers"]:
            c = self.call(inner["calls"][0])
            one = asked.setdefault(
                (inner["station"], c["fn"]), {"station": inner["station"], "times": 0, **c}
            )
            one["times"] += 1
        return {
            **self.call(entry),
            "station": visit["station"],
            "area": self.stations[visit["station"]]["area"],
            "keeps": self.way.keeps(visit),
            "main": found["main"],
            "keeper": found["keeper"],
            "depth": found["depth"],
            "by": {
                "station": found["by"]["station"],
                "fn": by["fn"],
                "code": f"{by['file']}#{by['fn']}",
                "says": self.source.function(by["file"], by["fn"])["says"],
            }
            if by
            else None,
            "inner": [self.call(c) for c in visit["calls"][1:]],
            "asked": list(asked.values()),
            "state": [{"name": k, "was": a, "now": b} for k, (a, b) in state.items()],
            "calls": [
                c["n"]
                for v in [visit, *found["asked"], *found["helpers"]]
                for w in self.way.all(v)
                for c in w["calls"]
            ],
            "effect": self.claims.effect(visit["calls"]),
            "change": change(entry["args"], opened(entry.get("result")))
            if "result" in entry
            else {},
        }

    # ---- a route, and a whole scenario

    def fill(self, text: str, value: object, where: str) -> str:
        """Put real values into a person's sentence. A name that isn't in the value is a mistake."""

        def one(m: re.Match) -> str:
            got = find(value, m[1])
            if got is None:
                self.problems.append(f"{where}: {{{m[1]}}} isn't in what was recorded")
                return "…"
            return str(got)

        return re.sub(r"\{(\w+)\}", one, text)

    def route(self, test: dict, recorded: dict, doc: dict[str, str]) -> dict:
        """One recorded test, as a way through the project."""
        calls = recorded["calls"]
        roots = self.way.visits(calls)
        main = self.way.request(roots)
        end = self.answered(main)
        answer = {"raised": end["raised"]} if "raised" in end else {"gave": opened(end["result"])}
        last = next(i for i, r in enumerate(roots) if r is main)
        looks = [self.call(r["calls"][0]) for r in roots[last + 1 :]]
        steps = [self.step(s) for s in self.way.steps(roots[: last + 1])]
        for number, step in enumerate(steps, 1):
            step["n"] = number
        self.number(steps)
        main_calls = 1 + max(
            c["n"] for r in roots[: last + 1] for v in self.way.all(r) for c in v["calls"]
        )
        log = self.logs.lines(calls, steps)
        self.logs.watched(doc["title"], steps, log)
        came = (c for c in calls if self.holds_message(c["args"]))
        asked = [r["calls"][0] for r in roots[: last + 1]] + list(islice(came, 1))
        sent = [opened(c["args"]) for c in asked]
        kind = doc.get("kind", "")
        self.judge(kind, test, answer, calls, recorded["result"])
        return {
            "test": test["id"],
            "line": test["line"],
            "title": doc["title"],
            "kind": kind,
            "result": recorded["result"],
            "rule": test["rule"],
            "proof": self.proof.read(test["id"], recorded, steps, answer, main_calls),
            "log": log,
            "follow": follow(steps, self.words.messages(sent)),
            "counts": self.counts(calls, steps),
            "steps": steps,
            "answer": answer,
            "looks": looks,
            "differs": self.claims.differs(answer, steps, looks),
            "starts": starts(doc, sent),
            "caught": sorted(
                {c["raised"]["$type"] + ": " + c["raised"]["says"] for c in calls if "raised" in c}
            ),
            "ends": self.fill(doc.get("ends", ""), answer, test["id"]),
            "took": round(1000 * recorded["took"], 1),
            "why": recorded["why"],
            "sent": sent,
        }

    def answered(self, main: dict) -> dict:
        """The call that made the answer. A server gives it away before its own first call ends."""
        first = main["calls"][0]
        if "raised" in first or self.holds_message(first.get("result")):
            return first
        calls = sorted((c for v in self.way.all(main) for c in v["calls"]), key=lambda c: c["n"])
        deep: dict[int, int] = {}
        for c in calls:
            deep[c["n"]] = deep.get(c["parent"], 0) + 1
        for fits in (lambda c: self.holds_message(c.get("result")), lambda c: "raised" in c):
            if found := [c for c in calls if fits(c)]:
                least = min(deep[c["n"]] for c in found)
                return [c for c in found if deep[c["n"]] == least][-1]
        return first

    def holds_message(self, value: object) -> bool:
        """Whether one of the project's own messages is in this value."""
        if isinstance(value, dict):
            inside = any(map(self.holds_message, value.values()))
            return bool(self.words.contract(value)) or inside
        return isinstance(value, list) and any(map(self.holds_message, value))

    def counts(self, calls: list[dict], steps: list[dict]) -> dict[str, int]:
        """How much of a route comes from the run, from the code, and from a person."""
        used = {f"{c['file']}#{c['fn']}" for c in calls}
        code = [self.source.code[x] for x in used]
        checks = [k for c in code for k in c["checks"]]
        parts = [self.stations[x] for x in {x["station"] for x in steps}]
        values = [v for c in calls for v in leaves([c["args"], c.get("result"), c["saw"]])]
        said = [c["says"] for c in code] + [k["why"] for k in checks]
        said += [x for p in parts for x in (p["name"], p["job"], p["without"], *p["never"])]
        said += [x["says"] for p in parts for x in p["rules"]]
        return {"calls": len(calls), "values": len(values), "functions": len(used),
                "checks": len(checks), "sentences": len([x for x in said if x])}  # fmt: skip

    @staticmethod
    def number(steps: list[dict]) -> None:
        """5 is a step; 5.1 and 5.2 are what it needed done before it could go on."""
        leg = inner = 0
        for step in steps:
            if step["depth"]:
                inner += 1
            else:
                leg, inner = leg + 1, 0
            step["no"] = f"{leg}.{inner}" if inner else str(leg)

    def judge(self, kind: str, test: dict, answer: dict, calls: list[dict], result: str) -> None:
        """Whether the run shows what its label says."""
        wanted = self.types.get("kinds", {}).get(kind)
        if wanted is None:
            self.problems.append(
                f"{test['id']}: there is no kind “{kind}”. "
                f"Choose from: {', '.join(self.types.get('kinds', {}))}"
            )
            return
        status = find(answer, "status")
        fits = (
            status in wanted.get("status", [])
            or (wanted.get("error") and "raised" in answer)
            or (wanted.get("caught") and any("raised" in c for c in calls))
        )
        if not fits:
            self.problems.append(
                f"{test['id']}: it is labelled “{kind}”, "
                f"but the run ended with {status or 'an error'}"
            )
        if result != "passed":
            self.problems.append(f"{test['id']}: the test {result}")

    @staticmethod
    def differs(a: dict, b: dict) -> bool:
        """Whether two routes part here. The part that waits for all the others is left out."""
        if a["main"] and b["main"] and a["code"] == b["code"]:
            return False

        def shape(step: dict) -> list:
            gave = step.get("gave")
            words = [v for v in (gave if isinstance(gave, list) else [gave]) if isinstance(v, bool)]
            plain = (
                {
                    k: v
                    for k, v in gave.items()
                    if isinstance(v, bool | str) and not re.search(r"\d", str(v))
                }
                if isinstance(gave, dict)
                else {}
            )
            return [
                step["code"],
                "raised" in step,
                [c["yes"] for c in step["checks"]],
                words,
                plain,
            ]

        return shape(a) != shape(b)

    def scenario(self, file: str, recorded: list[dict]) -> dict:
        """One test file: a person, a wish, and every way it can go."""
        doc = labels(ast.get_docstring(self.reader.trees[file]))
        for need in ("who", "wish", "where"):
            if need not in doc:
                self.problems.append(f"{file}: the scenario has no {need.capitalize()}")
        known = {t["id"]: t for t in self.tests if t["id"].startswith(file + "::")}
        routes = []
        for run in recorded:
            test = known[run["test"].split("[")[0]]
            node = self.source.locate(self.reader.trees[file], [test["id"].split("::")[1]])
            own = {"starts": doc.get("starts", ""), **labels(ast.get_docstring(node))}
            told = {k: run.get(k, "") for k in ("when", "commit", "changed", "old", "test")}
            told |= {"title": own["title"], "kind": own.get("kind", ""), "line": test["line"]}
            told |= {"result": run["result"], "why": run["why"], "steps": []}
            if not run["calls"]:  # it failed before it began, so there is nothing to show
                why = f"{run['test']}: {run['result']} before it began. {run['why']}"
                self.problems.append(why)
            elif not run.get("old"):  # the lines of an old run may mean something else by now
                told = {**self.route(test, run, own), **{k: told[k] for k in told if k != "steps"}}
            routes.append({**told, "setting": self.setting(run["test"], told["steps"])})
        bases: dict[str, int] = {}
        for number, route in enumerate(routes):
            if not route["steps"]:
                continue
            route["base"] = bases.setdefault(route["setting"], number)
            if route["base"] == number:
                continue
            way = routes[route["base"]]["steps"]
            pairs = zip(way, route["steps"], strict=False)
            same = next(
                (i for i, (a, b) in enumerate(pairs) if self.differs(a, b)),
                min(len(way), len(route["steps"])) - 1,
            )
            route["leaves"] = min(same, len(way) - 1)
        now = [r for r in routes if r["steps"]]
        kinds = {r["kind"] for r in routes}
        needed = [k for k, v in self.types.get("kinds", {}).items() if v.get("needed")]
        for wanted in needed:
            if len({r["line"] for r in routes}) == len(known) and wanted not in kinds:
                self.problems.append(f"{file}: no test plays a “{wanted}” of this scenario")
        self.problems += self.claims.borrowed(file, doc, now)
        named = self.fill(doc["title"], [r["sent"] for r in now], file) if now else ""
        plain = first(ast.get_docstring(self.reader.trees[file])).rstrip(".")
        return {
            "id": doc.get("scenario", ""),
            "title": named or plain,
            "who": doc.get("who", ""),
            "where": doc.get("where", ""),
            "wish": doc.get("wish", ""),
            "file": file,
            "was": self.reader.before(file, doc),
            "routes": routes,
            "table": table(now, self.stations),
            "waiting": len(known) - len({r["line"] for r in routes}),
        }

    def setting(self, test: str, steps: list[dict]) -> str:
        """The name of the setting that a test ran in: its own, or the one that has stand-ins."""
        known, own = self.types.get("settings", {}), re.search(r"\[(.+)\]$", test)
        if own and own[1] in known:
            return own[1]
        if not steps:
            return ""
        pretend = any(x["stand_in"] for x in steps)
        return next((k for k, s in known.items() if bool(s.get("stand_in")) == pretend), "")

    def scenarios(self) -> list[str]:
        """The test files that play a scenario."""
        return [
            f
            for f, tree in self.reader.trees.items()
            if self.reader.is_test(f) and "scenario" in labels(ast.get_docstring(tree))
        ]

    def tell(self, recorded: list[dict]) -> dict:
        """Everything the page needs, as plain data."""
        self.problems, self.logs.warnings, self.source.code = [], [], {}
        by_file: dict[str, list[dict]] = {file: [] for file in self.scenarios()}
        for run in recorded:
            by_file[run["test"].split("::")[0]].append(run)
        scenarios = [self.scenario(f, runs) for f, runs in by_file.items()]
        ran = {x["station"] for s in scenarios for r in s["routes"] for x in r["steps"]}
        for one in sorted(ran):
            if "not built" in self.stations[one].get("state", ""):
                self.problems.append(
                    f"{self.reader.header(one)} says that this part isn't built, but it ran"
                )
        text = json.dumps([s["routes"] for s in scenarios])
        types = {k: v for k, v in self.classes.items() if f'"$type": "{k}"' in text}
        return {
            "format": "tellback/3",
            "types": types,
            "own": self.types.get("audits", {}).get("means", ""),
            "name": self.root.name,
            "says": self.reader.purpose("."),
            "areas": self.parts.areas,
            "stations": self.stations,
            "contracts": {c["format"]: c for c in self.parts.contracts.values()},
            "scenarios": scenarios,
            "code": self.source.code,
            "problems": self.problems,
            "warnings": list(dict.fromkeys(self.logs.warnings)),
            "findings": list(self.claims.findings(scenarios)),
            "kinds": self.types.get("kinds", {}),
            "settings": self.types.get("settings", {}),
            "stage": self.types.get("stage", {}),
            "stand_in": self.types.get("stand_ins", {}).get("means", ""),
            "tests": len(self.tests),
        }

"""What a person still has to look at: changed rules, lines no test ran, and what is unknown."""

from collections import Counter
from collections.abc import Iterator

from tellback.data import Data
from tellback.fields import FIELDS

LEVELS = ("stop", "check", "know")
"""Don't merge before this is understood, look before you merge, and good to know."""


def said(stations: Data) -> dict[tuple[str, str], str]:
    """Every rule of every part, by part and number."""
    return {
        (part, rule["id"]): rule["says"]
        for part, station in stations.items()
        for rule in station["rules"]
    }


def rules(
    old: Data, new: Data, rows: list[Data], cases: list[Data] | None, edited: set[str]
) -> list[Data]:
    """Every rule that was added, reworded or taken out, with the tests that show it now.

    Without cases no test was run, so what shows a rule isn't known.
    """
    was, now = said(old), said(new)
    ran: list[Data] = cases or []
    linked: dict[tuple[str, str], list[Data]] = {
        (r["component"], r["key"]): [ran[i] for i, _ in r["matches"]] for r in rows
    }
    out: list[Data] = []
    for key in sorted(was.keys() | now.keys()):
        before, after = was.get(key, ""), now.get(key, "")
        if before == after:
            continue
        tests = linked.get(key, [])
        kind = "added" if not before else "removed" if not after else "changed"
        out.append(
            {
                "component": key[0],
                "name": new.get(key[0], old.get(key[0], {})).get("name", key[0]),
                "key": key[1],
                "is": kind,
                "was": before,
                "now": after,
                "tests": None if cases is None else [[t["id"], t["status"]] for t in tests],
                "test_changed": any(t["id"].split("[")[0] in edited for t in tests),
            }
        )
    return out


def item(level: str, says: str, why: str, view: str, at: str = "") -> Data:
    """One thing to look at, and where on the page it is."""
    return {"level": level, "says": says, "why": why, "go": {"view": view, "id": at}}


def look(whole: Data, stations: Data) -> list[Data]:
    """What a person should look at first, the most serious on top."""
    change, ways = whole["change"], whole["ways"]
    bad = [
        f"“{w['title']}” passed with the old code, and fails now"
        for w in ways
        if w["was"]["result"] == "passed" and w["now"]["result"] == "failed"
    ]
    if change is None and any(w["other"] and w["was"]["result"] != "not run" for w in ways):
        bad.append("Something goes another way now, and no change file says why")
    warn = [f"The message format {f} was changed" for f in whole["formats"]]
    if change:
        bad += change["wrong"]
        bad += [f"The test {t.split('::')[1]} {how or 'did not run'}"
                for t, how in whole["results"].items() if how != "passed"]  # fmt: skip
        touches = change["fields"].get("Touches", [])
        named = " ".join(x["says"] + x["from"] for x in touches).casefold()
        for part in (p for p in whole["parts"] if p["code"]):
            name = stations.get(part["id"], {}).get("name", part["id"])
            if name.casefold() not in named and part["id"].casefold() not in named:
                warn.append(f"{name} was changed, and “Touches” doesn't name it")
    for one in whole["asks"]:
        if one["is"] == "gone":
            warn.append(f"{one['fn']} no longer {one['says']}")
        elif not one["fault"] or not one["fault"]["by"]:
            warn.append(f"{one['fn']} now {one['says']}, and no test notices if that breaks")
    return [{"kind": "bad", "says": x} for x in bad] + [{"kind": "warn", "says": x} for x in warn]


def called(walks: list[Data]) -> str:
    """What these walkthroughs call now and did not before, the most common first."""
    new: Counter[str] = Counter()
    for w in walks:
        was = {name for s in w["before"] for name, _ in s["calls"]}
        new.update({name for s in w["after"] for name, _ in s["calls"]} - was)
    return ", ".join(
        f"{many} now also call{'s' if many == 1 else ''} {name.split(': ')[-1]}"
        for name, many in new.most_common(2)
    )


def walk_items(told: Data) -> Iterator[Data]:
    """What the walkthroughs ask a person to look at."""
    for w in told["walks"]:
        name = f"“{w['title']}” ({w['scenario']})"
        why = ", ".join(w["why"])
        if w["status"] == "fails":
            before = "was skipped" if w["was"]["result"] == "skipped" else "passed"
            yield item("stop", f"{name} {before} before and fails now", why, "walks", w["test"])
        if w["status"] == "skipped":
            says = f"{name} {w['was']['result']} before and is skipped now"
            yield item("check", says, w["now"]["why"], "walks", w["test"])
        if w["status"] == "unseen":
            says = f"{name} passed on both, and ran none of the project's code"
            yield item("know", says, "So there are no steps to compare", "walks", w["test"])
        if w["status"] == "differs":
            yield item("check", f"{name} goes another way now", why, "walks", w["test"])
        if w["status"] == "gone":
            yield item("check", f"{name} is no longer played", why, "walks", w["test"])
        if w["status"] == "broken":
            yield item("stop", f"{name} fails on both versions", why, "walks", w["test"])
    if inside := [w for w in told["walks"] if w["status"] == "inside"]:
        many = f"{len(inside)} walkthroughs end the same, but get there"
        says = many if len(inside) > 1 else "1 walkthrough ends the same, but gets there"
        why = called(inside) or ", ".join(sorted({x for w in inside for x in w["why"]})[:4])
        yield item("check", f"{says} another way", why, "walks", inside[0]["test"])


def suite_items(told: Data) -> Iterator[Data]:
    """What the runs of the two suites themselves leave open."""
    if told.get("quick"):
        return
    sides = [(told["evidence"][side], says) for side, says in (("head", "new"), ("base", "old"))]
    if not any(batch.get("suite", True) for batch, _ in sides):
        says = "No tests are named to run, so nothing says whether any pass"
        yield item("check", says, "Name them as suite in .tellback/languages.toml", "tests")
        return
    for batch, says in sides:
        if not batch["complete"]:
            many = f"only {len(batch['cases'])}" if batch["cases"] else "none"
            level = "stop" if says == "new" else "check"
            why = "What did not come back may fail"
            text = f"The {says} code's tests stopped early: {many} came back"
            yield item(level, text, why, "tests")
        for name in batch.get("unsteady", []):
            once = f"The test {name.split('::')[-1]} failed once, and passed when it ran again"
            yield item("check", f"{once} on the {says} code", name, "tests", name)


def test_items(told: Data) -> Iterator[Data]:
    """What the two runs of the suite ask a person to look at."""
    yield from suite_items(told)
    base = {t["id"]: t["status"] for t in told["evidence"]["base"]["cases"]}
    head = {t["id"]: t["status"] for t in told["evidence"]["head"]["cases"]}
    for name, status in head.items():
        if status == "failed":
            how = "passed before and fails now" if base.get(name) == "passed" else "fails"
            yield item("stop", f"The test {name.split('::')[-1]} {how}", name, "tests", name)
        if status == "skipped" and base.get(name) == "passed":
            says = f"The test {name.split('::')[-1]} passed before and is skipped now"
            yield item("check", says, name, "tests", name)
    for case in told["evidence"].get("probe", {}).get("cases", []):
        if case["status"] == "failed":
            yield item("stop", f"A reviewer's check fails: {case['id']}", "", "tests", case["id"])
    if told["evidence"]["base"]["complete"] and told["evidence"]["head"]["complete"]:
        for name in sorted(base.keys() - head.keys()):
            yield item("check", f"The test {name.split('::')[-1]} is gone", name, "tests", name)


def rule_items(told: Data) -> Iterator[Data]:
    """What the rules and the changed lines ask a person to look at."""
    for r in told["rules"]:
        name, at = f"Rule {r['key']}", f"{r['component']}/{r['key']}"
        if r["is"] == "removed":
            yield item("check", f"{name} was removed", r["was"], "rules", at)
        elif r["tests"] == []:
            yield item("check", f"{name} has no test", r["now"], "rules", at)
        elif r["is"] == "changed" and r["tests"] and not r["test_changed"]:
            says = f"{name} was reworded, and no test of it changed"
            yield item("check", says, r["now"], "rules", at)
    for path, lines in told["unrun"].items():
        many = "lines" if "," in lines or "-" in lines else "line"
        says = f"In new code, no test runs {path} {many} {lines}"
        yield item("check", says, "A fault there would go unnoticed", "code", path)


def attention(told: Data) -> list[Data]:
    """What to look at before saying yes, the most serious first."""
    out = [*walk_items(told), *test_items(told), *rule_items(told)]
    repeats = ("passed with the old code", "goes another way now")
    for one in told["look"]:
        if not any(x in one["says"] for x in repeats):
            level = "stop" if one["kind"] == "bad" else "check"
            out.append(item(level, one["says"], "", "overview"))
    if told["change"] is None and told["files"]:
        says = "No change note says what this was meant to do"
        out.append(item("know", says, "A draft is ready to correct", "rules", "note"))
    return sorted(out, key=lambda x: LEVELS.index(x["level"]))


def ledger(told: Data) -> list[Data]:
    """What this review rests on, and what it could not check."""
    out: list[Data] = []

    def add(says: str, *, done: bool) -> None:
        out.append({"done": done, "says": says})

    played = sum(
        bool(w["before"] or w["status"] in ("same", "runs", "unseen")) for w in told["walks"]
    )
    add(f"{played} walkthroughs were played on the old and on the new code", done=bool(played))
    if told["quick"]:
        says = "A quick look: the tests were not run, so nothing says whether they pass"
        add(says, done=False)
        add("Values that look like an id or a time were not compared", done=False)
    else:
        for side, says in (("base", "old"), ("head", "new")):
            batch = told["evidence"][side]
            many = f"{len(batch['cases'])} tests ran on the {says} code"
            add(many if batch["complete"] else f"{many}, and it stopped", done=batch["complete"])
    if told["asks"]:
        add(f"{len(told['asks'])} changed places were checked for a test that notices", done=True)
    if told["change"] is None:
        add("Nothing says what was asked for, so nothing here checks it", done=False)
    else:
        add("The change note was held against the request, the code and the tests", done=True)
    add("No program can tell whether this is what you meant. Read the walkthroughs", done=False)
    return out


def note(told: Data) -> str:
    """A draft of the change note, for a person to correct. Every line says where it is from."""
    code = [f for p in told["parts"] if p["code"] for f in p["files"][:1]]
    same = [w for w in told["walks"] if w["status"] == "same"]
    other = [w for w in told["walks"] if w["status"] in ("differs", "new", "fails", "skipped")]
    ask = {name: f"- TODO: {question} `assumed`" for name, question in FIELDS.items()}
    touches = [f"- The code around `{f}` `code: {f}`" for f in code]
    ask["Touches"] = "\n".join(touches) or "- Nothing that runs `assumed`"
    kept = [f"- “{w['title']}” ends as before `assumed`" for w in same[:5]]
    ask["Must not change"] = "\n".join(kept) or "- TODO: what stays `assumed`"
    proof = [f"- “{w['title']}” `{w['test'].split('[')[0]}`" for w in other[:5]]
    ask["Proof"] = "\n".join(f"{x} `assumed`" for x in proof) or ask["Proof"]
    ask["Examples"] = (
        "| Kind | Given | When | Then | Test |\n|---|---|---|---|---|\n"
        "| works | TODO | TODO | TODO | `assumed` |"
    )
    fields = "\n\n".join(f"## {name}\n{ask[name]}" for name in FIELDS)
    return (
        f"# TODO: what changes\n\n> TODO: paste what you asked for, in your own words\n\n{fields}\n"
    )

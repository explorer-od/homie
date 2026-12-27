"""Checks a checkout: plays every recorded run on its code and compares what homie did with what is expected."""

import datetime
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from docs.walkthrough.judge import STATES, Verdict, judge
from docs.walkthrough.make.repo import HERE, Repo, runs, words

ROOT = HERE.parents[1]
EXPECTED = HERE / "expected.json"
KEPT = set("status spoken shown lines signal waiting title what error details receiver".split())
HANDED_OUT = re.compile(r"\b(job|patch|rc|ask|ev|PAIR)-[0-9A-Za-z]+")
GROUPS = {"runs": "One home, from the first patch on", "routes": "Every way of “Shampoo is over”"}
GROUPS |= {"acts": "Several people in one home"}


LABELS = {state: state.upper() for state in STATES} | {"fixed": "FAULT GONE"}


class CheckError(Exception):
    """The check could not be made. The message says what to do."""


def _same(text: str) -> str:
    """The text without the numbers that are new in every run."""
    return HANDED_OUT.sub(r"\1-…", text)


def _answers(result: object) -> list[dict]:
    """Everything that was sent back, in order."""
    if isinstance(result, list):
        return [answer for one in result for answer in _answers(one)]
    if not isinstance(result, dict):
        return []
    if "sent" in result:
        said = [{k: v for k, v in one.items() if k in KEPT} for one in result["sent"]]
        return said + ([{"closed": result["closed"]}] if "closed" in result else [])
    if "http" in result:
        error = result.get("body", {}).get("error")
        return [{"http": result["http"], **({"error": error} if error else {})}]
    return [answer for one in result.values() for answer in _answers(one)]


def _noted(change: dict) -> str:
    """One change beside the list: a line of the home's log, or a setting."""
    if change["where"] == "log":
        return _same(f"log: {change['row']['event_type']} {change['row']['detail']}")
    if change["where"] == "settings":
        gone = " removed" if change.get("after") is None and change.get("before") else ""
        return f"saved: {change['key'].split('/')[0]}{gone}"
    return change["where"]


def brief(run: dict) -> dict:
    """The part of a run that must stay the same: answers, what is stored, what is noted, and every step."""
    if "broken" in run:
        return {"broken": run["broken"]}
    entries = [c for c in run["changes"] if c["where"] == "entries"]
    rest = [_noted(c) for c in run["changes"] if c["where"] != "entries"]
    return {
        "answers": _answers(run["result"]),
        "stored": [f"{c['what']} {c['row']['value']}" for c in entries],
        "noted": sorted(rest) + [_same(line) for line in run["developer_log"]],
        "steps": [call["fn"] for call in run["calls"]],
    }


def _scene(act: dict) -> dict:
    """What is compared of a scene with several people."""
    if "broken" in act:
        return act
    return {
        "answers": [
            {"http": one["http"], **{k: v for k, v in one["answer"].items() if k in KEPT}}
            for one in act["said"]
        ],
        "stored": act["list"],
        "noted": [" ".join(line) for line in act["log"]],
        "steps": [],
    }


def played(*, server: bool = False) -> dict[str, dict[str, dict]]:
    """Every run on the code of this checkout, in a process of its own. An error stops one run, not the check.

    With `server`, the runs go over the network to homie's web server and its encrypted store.
    """
    with tempfile.TemporaryDirectory() as folder:
        command = [sys.executable, "-m", "docs.walkthrough.record", folder, "--check"]
        command += ["--server"] * server
        done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
        if done.returncode:
            last = (done.stderr.strip().splitlines() or ["no reason given"])[-1]
            raise CheckError(f"homie's code could not be started for the check. {last}")
        seen = {
            p.stem: json.loads(p.read_text(encoding="utf-8")) for p in Path(folder).glob("*.json")
        }
    acts = seen["home"]["acts"]
    return {
        "runs": {run["id"]: run for run in seen["runs"]},
        "routes": {run["id"]: run for run in seen["routes"]},
        "acts": {name: {"id": name, **act} for name, act in acts.items()},
    }


def briefly(name: str, run: dict) -> dict:
    """The part of a run that is compared. The name begins with its group."""
    return _scene(run) if name.startswith("acts") else brief(run)


def _title(group: str, run: dict) -> str:
    return run.get("title") or " and ".join(
        f"“{one['says']}” at the {one['at']}" for one in run.get("said", [])
    )


# ---- the recording that runs are compared with


def keep_expected() -> str:
    """Record what this commit does as what is expected from now on. It must be exactly a commit."""
    repo = Repo(ROOT)
    state = repo.state()
    if changed := [name for name in state["changed"] if runs(name)]:
        raise CheckError(
            "the recording must name one commit, and these files differ from it: "
            + ", ".join(changed[:5])
        )
    names: dict[str, int] = {}
    kept: dict[str, dict] = {}
    for group, found in played().items():
        for name, run in found.items():
            short = briefly(group, run)
            if "broken" in short:
                raise CheckError(f"{name} stopped with an error: {short['broken']}")
            steps = [names.setdefault(step, len(names)) for step in short.pop("steps")]
            kept[f"{group}/{name}"] = {
                "title": _title(group, run),
                **short,
                "steps": " ".join(map(str, steps)),
            }
    day = datetime.datetime.now(tz=datetime.UTC).date().isoformat()
    top = json.dumps({"commit": repo.code_commit(), "day": day})[1:-1]
    lines = ",\n".join(
        f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in kept.items()
    )
    text = f'{{\n{top},\n"functions": {json.dumps(list(names))},\n"runs": {{\n{lines}\n}}\n}}\n'
    EXPECTED.write_text(text, encoding="utf-8")
    return f"kept {len(kept)} runs of commit {repo.code_commit()[:7]} as what is expected"


def _expected() -> dict:
    kept = json.loads(EXPECTED.read_text(encoding="utf-8"))
    names = kept["functions"]
    for run in kept["runs"].values():
        run["steps"] = [names[int(number)] for number in run["steps"].split()]
    return kept


# ---- the promises that specs and item files make


def _stated(repo: Repo) -> dict[str, list[dict]]:
    """What specs and item files say about a run, each with the line that says it."""
    gaps = {gap["id"]: gap for gap in words("gaps")["gaps"]}
    out: dict[str, list[dict]] = {}
    for promise in words("promises")["promises"]:
        note = f"the promise “{promise['says']}”"
        placed = {**promise, **repo.place(promise["file"], promise["find"], note)}
        if "gap" in promise:
            placed["fault"] = gaps[promise["gap"]]["today"]
        for run in promise["runs"]:
            out.setdefault(run, []).append(placed)
    return out


# ---- the report


def _where(run: dict | None, step: int | None) -> dict | None:
    calls = (run or {}).get("calls") or []
    if step is None or not calls:
        return None
    call = calls[min(step, len(calls) - 1)]
    where = {"fn": call["fn"], "file": call["at"].rsplit(":", 1)[0], "n": call["n"]}
    broke = calls[step - 1].get("raised") if 0 < step <= len(calls) else None
    return {**where, "raised": f"{broke['type']}: {broke['message']}"} if broke else where


def check() -> dict:
    """Play everything on this checkout, and say of each run whether it does what is expected."""
    repo, kept = Repo(ROOT), _expected()
    stated, found = _stated(repo), played()
    rows, known = [], set()
    for group, all_ in found.items():
        for name, run in all_.items():
            key = f"{group}/{name}"
            known.add(key)
            now, before = briefly(group, run), kept["runs"].get(key)
            if before is None:
                verdict = Verdict("changed", "This run is new. Nothing is expected of it yet.")
            else:
                verdict = judge(before, stated.get(key, []), now)
            rows.append(
                _row(key, _title(group, run), verdict, before, now, stated.get(key, []), run)
            )
    for key, before in kept["runs"].items():
        if key not in known:
            verdict = Verdict(
                "failed", "The run could not be played. An earlier one stopped the home."
            )
            rows.append(
                _row(key, before["title"], verdict, before, None, stated.get(key, []), None)
            )
    count = {state: sum(row["state"] == state for row in rows) for state in STATES}
    return {
        **repo.state(),
        "groups": GROUPS,
        "expected": {"commit": kept["commit"], "day": kept["day"]},
        "count": count,
        "rows": rows,
    }


def _row(  # one line of the report, with both sides whole
    key: str,
    title: str,
    verdict: Verdict,
    before: dict | None,
    now: dict | None,
    stated: list[dict],
    run: dict | None,
) -> dict:
    def side(one: dict | None) -> dict | None:
        if one is None or "broken" in one:
            return one
        return {k: one[k] for k in ("answers", "stored", "noted")} | {"steps": len(one["steps"])}

    group, name = key.split("/", 1)
    kept = ("says", "file", "line", "gap", "stale")
    return {
        "group": group,
        "id": name,
        "title": title,
        "state": verdict.state,
        "why": verdict.why,
        "step": verdict.step,
        "at": _where(run, verdict.step),
        "expected": side(before),
        "actual": side(now),
        "stated": [{k: promise[k] for k in kept if k in promise} for promise in stated],
    }


def told(report: dict) -> str:
    """The report for a terminal: everything that did not simply pass, then the count."""
    out = []
    for row in report["rows"]:
        if row["state"] != "passed":
            out.append(f"{LABELS[row['state']]:<12} {row['title']}\n             {row['why']}")
            if row["at"]:
                if "raised" in row["at"]:
                    out.append(f"             An error came before it. {row['at']['raised']}")
                step = f"step {row['step'] + 1}, {row['at']['fn']} in {row['at']['file']}"
                out.append(f"             First difference: {step}")
    count, expected = report["count"], report["expected"]
    out.append("")
    out.append(
        ", ".join(f"{number} {LABELS[state].lower()}" for state, number in count.items() if number)
    )
    files = len(report["changed"])
    changed = f", with {files} changed file{'s' * (files != 1)}" if files else ""
    out.append(f"checked {report['branch']} at {report['commit'][:7]}{changed}")
    out.append(
        f"expected: the specs and skill files where they say so, else a recording of commit "
        f"{expected['commit'][:7]} from {expected['day']}"
    )
    return "\n".join(out)

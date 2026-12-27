"""Every way one sentence can go: the recorded request with its steps, and the three ways that no recording can show."""

from docs.walkthrough.make.repo import words
from docs.walkthrough.make.steps import TOLD, card, did, steps

USUAL = {
    "id": "good",
    "name": "All goes well",
    "verdict": "ok",
    "why": "The usual route.",
    "at": None,
}
MISHEARD = "Sham pool"


def ended(run: dict) -> dict:
    """What a request came to: what is heard, and what changed."""
    sent = (run["result"].get("sent") or [{}])[-1]
    said, shown = sent.get("spoken"), sent.get("shown")
    hears = (
        f"“{said}”" if said else f"Nothing. The patch may show: “{shown}”" if shown else "Nothing."
    )
    entries = [
        f"{c['what']} {c['row']['value']}" for c in run["changes"] if c["where"] == "entries"
    ]
    return {
        "hears": hears,
        "list": ", ".join(entries).capitalize() or "Nothing on the list changed",
        "log": [c["row"] for c in run["changes"] if c["where"] == "log"],
    }


def _retitled(step: dict, title: str, rows: list[list], gives: dict, op: dict) -> dict:
    changed = {"title": TOLD[title][0], "by": title, "did": rows, "gives": gives, "op": op}
    return {**step, **changed, "ok": False}


def _imagined(name: str, first: dict) -> dict:
    """The patch's own trouble. Nobody has written its program, so this follows homie's plan."""
    if name == "offline":
        sign = card(
            "a sign on the patch", [("you see", "homie isn't there")], {"by": "homie's plan"}
        )
        rows = [did("say.words", None), did("say.send", ok=False), did("say.offline.shows", None)]
        op = {"k": "send", "a": "Shampoo is over", "b": "homie", "bad": True}
        return _retitled(first, "say.offline", rows, sign, op)
    heard = f"{MISHEARD} is over"
    rows = [did("say.words", None), did("say.misheard.word", ok=False)]
    op = {"k": "turn", "a": "sound", "tool": "speech port", "b": heard, "bad": True}
    gives = card("a wrong message", [("words", heard)], {"text": heard})
    return _retitled(first, "say.misheard", rows, gives, op)


def _lost(usual: list[dict], again: list[dict]) -> list[dict]:
    """The first answer never arrives, and the same message comes again."""
    rows = [did("send.asker", ok=False), did("send.keeps", ok=False)]
    gives = card("you hear", [("you hear", "nothing")], {"arrived": False})
    op = {**usual[-1]["op"], "bad": True}
    lost = _retitled(usual[-1], "send.lost", rows, gives, op)
    store = next(n for n, step in enumerate(again) if step["id"] == "store")
    back = {**again[0], "title": TOLD["say.again"][0], "by": "say.again"}
    return [*usual[:-1], lost, back, *again[store:]]


def _steps(name: str, run: dict, usual: list[dict]) -> list[dict]:
    if name in {"offline", "misheard"}:
        return [_imagined(name, usual[0])]
    found = steps(run)
    if name == "answer-lost":
        return _lost(usual, found)
    if title := {"again": "say.again", "undone": "say.late"}.get(name):
        found[0] |= {"title": TOLD[title][0], "by": title}
    return found


def _fork(at: str | None, found: list[dict], usual: list[dict]) -> int:
    """The step where a route leaves the usual one."""
    if at is None:
        return -1
    names = [step["id"] for step in found]
    return names.index(at) if at in names else min(len(names), len(usual)) - 1


def routes(recorded: list[dict]) -> list[dict]:
    """The usual route first, then every other one."""
    runs = {run["id"]: run for run in recorded}
    usual, out = steps(runs["good"]), []
    for given in (USUAL, *words("routes")["routes"]):
        run = runs.get(given["id"])
        found = _steps(given["id"], run, usual)
        end = ended(run) if run else {"hears": "Nothing.", "list": "", "log": []}
        if given["id"] == "misheard":
            end["hears"] = f"“Added {MISHEARD} to the list.”, by the plan"
        out.append(
            {
                **given,
                "steps": found,
                "fork": _fork(given["at"], found, usual),
                "end": end,
                "run": run,
            }
        )
    return out


def followed(run: dict, name: str, verdict: str = "ok") -> dict:
    """Any other recorded request as a route: one from a scene, or one that was typed."""
    given = {**USUAL, "id": run["id"], "name": name, "verdict": verdict, "why": run.get("note", "")}
    return {**given, "steps": steps(run), "fork": -1, "end": ended(run), "run": run}

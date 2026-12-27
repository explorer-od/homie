"""The whole home: what happens at each patch, and with several people at once."""

import threading

from docs.walkthrough.record.house import (
    HOME,
    PATCHES,
    WATCHED,
    House,
    hello,
    item,
    new_house,
    request,
    watch,
)

SAYS = "Shampoo is over"
SHOWN = ("request_id", "status", "spoken", "shown", "lines", "signal")
FULL_LIST = [("kitchen", f"{thing} is over") for thing in ("Milk", "Soap", "Rice", "Salt")]
ACTS = {
    "one": ([("bathroom", SAYS)], []),
    "each-add": (
        [
            ("bathroom", SAYS),
            ("kitchen", "Milk is over"),
            ("fridge", "Eggs are over"),
            ("nightstand", "Tea is over"),
        ],
        [],
    ),
    "each-list": ([(at, "show list") for at in PATCHES], FULL_LIST),
    "same-thing": ([("bathroom", SAYS), ("nightstand", "shampoo is over")], []),
    "undo-elsewhere": ([("bathroom", SAYS), ("kitchen", "undo"), ("bathroom", "undo")], []),
    "phone-asks": ([("phone", SAYS)], []),
    "both-hear": ([("kitchen", "Rice is over"), ("fridge", "Rice is over")], []),
}
"""What is said, and what was said before. All in one home."""


def fresh() -> House:
    """A home with all four patches, the approving phone and the lists skill."""
    house = new_house(engine=False)
    for label, parts in PATCHES.items():
        house.pair(label, parts)
    house.pair("phone", ["mic", "screen"], approver=True)
    house.add_skill(item("lists"))
    for label, parts in PATCHES.items():
        house.socket(label, hello(parts))
    return house


def _say(house: House, at: str, text: str, number: str, language: str = "en") -> dict:
    result = house.socket(at, request(number, text, language))
    answer = (result.get("sent") or [{}])[-1]
    shown = {key: answer.get(key) for key in SHOWN}
    return {"at": at, "says": text, "http": result.get("http"), "answer": shown, "raw": answer}


def _log(house: House) -> list[list[str]]:
    return [[e.event_type, e.detail] for e in house.store.read_events(HOME, deadline_s=1)]


def _act(said: list[tuple[str, str]], before: list[tuple[str, str]]) -> dict:
    house = fresh()
    for number, (at, text) in enumerate(before):
        _say(house, at, text, f"z-{number}")
    known = len(_log(house))
    heard = [_say(house, at, text, f"{at[0]}-{n}") for n, (at, text) in enumerate(said, 1)]
    return {"said": heard, "list": house.list_values(), "log": _log(house)[known:]}


def _languages() -> dict:
    house = fresh()
    known = len(_log(house))
    heard = [
        _say(house, "kitchen", "साखर संपली", "k-1", "mr"),
        _say(house, "nightstand", "चाय खत्म हो गई", "n-1", "hi"),
    ]
    return {"said": heard, "list": house.list_values(), "log": _log(house)[known:]}


def _at_once() -> dict:
    """Two people in the same moment. The server gives each message a thread of its own, so this does too."""
    house, heard, start = fresh(), {}, threading.Barrier(2)

    def speak(at: str, text: str) -> None:
        start.wait()
        heard[at] = _say(house, at, text, f"{at[0]}-1")

    said = [("bathroom", SAYS), ("kitchen", "Milk is over")]
    threads = [threading.Thread(target=speak, args=pair) for pair in said]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    in_order = [heard[at] for at, _ in said]
    return {"said": in_order, "list": sorted(house.list_values()), "log": _log(house)[-2:]}


def _tried(name: str) -> dict:
    """One scene. In a check, an error inside homie is its result."""
    try:
        if name == "languages":
            return _languages()
        return _at_once() if name == "two-at-once" else _act(*ACTS[name])
    except Exception as error:
        if not WATCHED.keep_errors:
            raise
        return {"broken": f"{type(error).__name__}: {error}"}


def _caller(house: House, at: str) -> dict:
    """What homie knows about whoever holds this patch, from the key alone."""
    caller = house.rt.front_door.verify(house.tokens[at], source="10.0.0.5")
    known = {name: getattr(caller, name) for name in ("home_id", "patch_id", "label", "approver")}
    return {**known, "parts": list(caller.parts)}


def scenes() -> dict:
    """What several people get at several patches."""
    return {name: _tried(name) for name in (*ACTS, "languages", "two-at-once")}


def home() -> dict:
    """The patches, the scenes, and the same request followed from each of the other patches."""
    house, traces = fresh(), {}
    parts = {**PATCHES, "phone": ["mic", "screen"]}
    patches = {at: {"parts": has, "caller": _caller(house, at)} for at, has in parts.items()}
    for at in (label for label in PATCHES if label != "bathroom"):
        message = request(f"{at[0]}-1", SAYS)
        seen = watch(
            own := fresh(),
            {"at": at, "says": SAYS},
            lambda own=own, at=at, m=message: own.socket(at, m),
        )
        traces[at] = {"id": f"good-{at}", "title": f"From the {at}", "note": "", **seen}
    return {"patches": patches, "acts": scenes(), "traces": traces}

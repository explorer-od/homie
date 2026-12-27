"""The whole home: what happens at each patch, and with several people at once."""

import threading

from docs.walkthrough.make.repo import words
from docs.walkthrough.record.house import (
    HOME,
    PATCHES,
    WATCHED,
    House,
    hello,
    item,
    made,
    new_house,
    request,
    watch,
)

SAYS = "Shampoo is over"
SHOWN = ("request_id", "status", "spoken", "shown", "lines", "signal")
FULL_LIST = [("kitchen", f"{thing} is over", "en") for thing in ("Milk", "Soap", "Rice", "Salt")]
ACTS = {
    "one": ([("bathroom", SAYS, "en")], []),
    "each-add": (
        [
            ("bathroom", SAYS, "en"),
            ("kitchen", "Milk is over", "en"),
            ("fridge", "Eggs are over", "en"),
            ("nightstand", "Tea is over", "en"),
        ],
        [],
    ),
    "each-list": ([(at, "show list", "en") for at in PATCHES], FULL_LIST),
    "same-thing": ([("bathroom", SAYS, "en"), ("nightstand", "shampoo is over", "en")], []),
    "undo-elsewhere": (
        [("bathroom", SAYS, "en"), ("kitchen", "undo", "en"), ("bathroom", "undo", "en")],
        [],
    ),
    "phone-asks": ([("phone", SAYS, "en")], []),
    "both-hear": ([("kitchen", "Rice is over", "en"), ("fridge", "Rice is over", "en")], []),
    "languages": ([("kitchen", "साखर संपली", "mr"), ("nightstand", "चाय खत्म हो गई", "hi")], []),
    "two-at-once": ([("bathroom", SAYS, "en"), ("kitchen", "Milk is over", "en")], []),
    "private": ([("nightstand", "read my diary", "en")], []),
}
"""What is said, where and in which language, and what was said before. All in one home."""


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


def _heard(house: House, at: str, text: str, language: str, number: str) -> dict:
    result = house.socket(at, request(number, text, language))
    answer = (result.get("sent") or [{}])[-1]
    shown = {key: answer.get(key) for key in SHOWN}
    return {"at": at, "says": text, "http": result.get("http"), "answer": shown}


def _log(house: House) -> list[list[str]]:
    return [[e.event_type, e.detail] for e in house.store.read_events(HOME, deadline_s=1)]


def _ready(name: str) -> tuple[House, list[tuple[str, str, str]], int]:
    """The home of a scene, what will be said in it, and how long its log is."""
    house, (said, before) = fresh(), ACTS[name]
    if name == "private":
        house.add_skill(made("made.diary", "^read my diary$", "collection.list", about="person"))
    for number, earlier in enumerate(before):
        _heard(house, *earlier, f"z-{number}")
    return house, said, len(_log(house))


def _act(name: str) -> dict:
    house, said, known = _ready(name)
    heard = [_heard(house, *one, f"{one[0][0]}-{n}") for n, one in enumerate(said, 1)]
    return {"said": heard, "list": house.list_values(), "log": _log(house)[known:]}


def _at_once(name: str) -> dict:
    """Two people in the same moment. The server gives each message a thread of its own, so this does too."""
    (house, said, _), heard, start = _ready(name), {}, threading.Barrier(2)

    def speak(at: str, text: str, language: str) -> None:
        start.wait()
        heard[at] = _heard(house, at, text, language, f"{at[0]}-1")

    threads = [threading.Thread(target=speak, args=one) for one in said]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    in_order = [heard[at] for at, _, _ in said]
    return {"said": in_order, "list": sorted(house.list_values()), "log": _log(house)[-2:]}


def _tried(name: str) -> dict:
    """One scene. In a check, an error inside homie is its result."""
    try:
        return _at_once(name) if name == "two-at-once" else _act(name)
    except Exception as error:
        if not WATCHED.keep_errors:
            raise
        return {"broken": f"{type(error).__name__}: {error}"}


def scenes() -> dict:
    """What several people get at several patches."""
    return {name: _tried(name) for name in ACTS}


def traces(wanted: set[str]) -> dict:
    """Every request of some scenes, followed through homie: `each-list-2` is the second one of that scene."""
    out = {}
    for name in sorted(wanted):
        house, said, _ = _ready(name)
        for n, (at, text, language) in enumerate(said, 1):
            message = request(f"{at[0]}-{n}", text, language)
            says = {"at": at, "says": text}
            seen = watch(house, says, lambda at=at, m=message: house.socket(at, m))
            out[f"{name}-{n}"] = {"id": f"{name}-{n}", "title": f"“{text}” at the {at}", **seen}
    return out


def home() -> dict:
    """The scenes, and each request of the ones that the page shows."""
    shown = {one["scene"] for one in words("scenarios")["scenarios"] if "scene" in one}
    return {"acts": scenes(), "traces": traces(shown)}

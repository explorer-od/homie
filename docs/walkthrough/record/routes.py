"""One sentence and every way it can go: “Shampoo is over” at the bathroom patch, in a fresh home each time."""

import json
import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass

from docs.walkthrough.record.house import (
    HOME,
    PATCHES,
    WATCHED,
    House,
    hello,
    item,
    request,
    runtime,
    watch,
    wire,
)
from harness.ports.errors import PortTimeoutError, StorageFullError

SAYS = "Shampoo is over"
BATHROOM = PATCHES["bathroom"]
MEASURED = 40
"""How often each way is timed. The page shows the middle value."""

type Act = Callable[[House], object]


@dataclass(frozen=True)
class Way:
    """One way a request can go: how the home is prepared, and what is done."""

    id: str
    title: str
    prepare: Act = lambda house: None
    work: Act = lambda house: say(house)
    note: str = ""


def say(house: House, text: str = SAYS, number: str = "b-1", at: str = "bathroom") -> dict:
    """Send one sentence."""
    return house.socket(at, request(number, text))


def fresh() -> House:
    """A home with four patches, the approving phone and the lists skill."""
    house = House(engine=False)
    house.pair("bathroom", BATHROOM)
    house.pair("kitchen", PATCHES["kitchen"])
    house.pair("lamp", ["mic", "light"])
    house.pair("phone", ["mic", "screen"], approver=True)
    house.add_skill(item("lists"))
    house.socket("bathroom", hello(BATHROOM))
    house.clock.advance(60)
    return house


def skill(name: str, title: str, pattern: str, **facts: str) -> dict:
    """A skill invented for one way."""
    phrase = {
        "language": "en",
        "pattern": pattern,
        "reply_done": "Done: {entry}.",
        "reply_exists": "{entry} is there already.",
        "reply_failed": "I couldn't do that.",
    }
    ability = {
        "id": f"{name}.do",
        "description": title,
        "action": "collection.add",
        "collection": "shopping",
        "undo": "yes",
        "about": facts.get("about", "home"),
        "effect": "changes",
        "leaves": "no",
        "phrases": [phrase],
    }
    data = {
        "format": "homie.item/1",
        "id": name,
        "kind": facts.get("kind", "skill"),
        "version": "1.0.0",
    }
    return {**data, "title": title, "collections": ["shopping"], "abilities": [ability]}


OVER = "^(?P<entry>.+?) is over$"


def breaks(name: str, error: Exception, only: str = "") -> Act:
    """A store that fails in one call, from now on."""

    def prepare(house: House) -> None:
        real = getattr(house.store, name)

        def call(*args: object, **more: object) -> object:
            if not only or args[1] == only:
                raise error
            return real(*args, **more)

        setattr(house.store, name, call)

    return prepare


def before_doing(change: Callable[[House, object], None]) -> Act:
    """Something that happens between the yes and the doing."""

    def prepare(house: House) -> None:
        real = house.rt.runner.run

        def run(decision: object, *args: object) -> object:
            change(house, decision)
            return real(decision, *args)

        house.rt.runner.run = run

    return prepare


def instead_of_lists(data: dict) -> Act:
    """Another skill that knows the sentence, in place of the lists skill."""

    def prepare(house: House) -> None:
        house.rt.registry.switch_off(HOME, "homie.lists")
        house.add_skill(data)

    return prepare


def _three_wrong(house: House) -> None:
    for key in ("wrong-1", "wrong-2", "wrong-3"):
        house.socket(key, request("x", SAYS))


def _tamper(house: House) -> None:
    saved, key = house.store._kv[HOME], ("registry", "homie.lists")
    saved[key] = saved[key].replace("Household Lists", "Household Listz")


def _new_version(house: House, _: object) -> None:
    house.add_skill(item("lists") | {"version": "1.0.1"})


def _saved_without_answer(house: House) -> None:
    real = house.store.append_entry

    def call(*args: object, **more: object) -> None:
        real(*args, **more)
        raise PortTimeoutError("storage deadline exceeded")

    house.store.append_entry = call


def _undone(house: House) -> None:
    say(house)
    say(house, "undo", "b-2")


BUSY, FULL = PortTimeoutError("storage busy"), StorageFullError("storage full")
EMPTY = {"format": "homie.request/1", "request_id": "b-1", "text": ""}
WAYS = [
    Way("good", "All goes well"),
    # at the door
    Way("wrong-key", "The key is wrong", work=lambda h: say(h, at="not-a-real-key")),
    Way(
        "removed",
        "The patch was removed",
        lambda h: h.rt.front_door.remove(HOME, h.patch_id("bathroom")),
    ),
    Way("slowed", "Too many wrong keys", _three_wrong, lambda h: say(h, at="wrong-4")),
    Way("key-list-down", "The list of keys can't be read", breaks("get_kv", BUSY, "token_index")),
    # the message
    Way("malformed", "The message is broken", work=lambda h: h.socket("bathroom", EMPTY)),
    Way("stopping", "homie is shutting down", lambda h: h.rt.stop()),
    # what is on offer
    Way(
        "skill-off",
        "The skill is switched off",
        lambda h: h.rt.registry.switch_off(HOME, "homie.lists"),
    ),
    Way("skill-changed", "Somebody changed the skill", _tamper),
    Way(
        "no-mic",
        "The skill needs a part that's broken",
        lambda h: h.socket("bathroom", hello(["speaker", "light"])),
    ),
    Way(
        "bad-pattern",
        "Another skill has a broken phrase",
        lambda h: h.add_skill(skill("made.broken", "A broken one", "add (?P<entry>.+")),
    ),
    # the words
    Way("unknown", "Nobody knows this sentence", work=lambda h: say(h, "The shampoo smells nice")),
    Way(
        "two-match",
        "Two skills know it",
        lambda h: h.add_skill(skill("made.twin", "The twin", OVER)),
    ),
    Way("question", "It's a question", work=lambda h: say(h, "Shampoo is over?")),
    Way("too-long", "The name is far too long", work=lambda h: say(h, f"Sham{'poo' * 70} is over")),
    # permission
    Way(
        "needs-yes",
        "It needs somebody's yes",
        instead_of_lists(skill("made.outside", "Another list", OVER, kind="mcp")),
    ),
    Way(
        "private",
        "It's private",
        instead_of_lists(skill("made.private", "My own list", OVER, about="person")),
    ),
    # the note for undo
    Way("note-full", "The disk is full", breaks("put_kv", FULL, "undo_target")),
    # doing it
    Way(
        "old-decision",
        "The yes is too old",
        before_doing(lambda house, _: house.clock.advance(6)),
        note="For this recording the clock was moved six seconds ahead between the yes and the doing.",
    ),
    Way(
        "used-decision",
        "The yes was used before",
        before_doing(lambda house, yes: house.rt.runner._used_decisions.add(yes.decision_id)),
        note="For this recording the decision was marked as used beforehand. homie's own code never hands in the "
        "same one twice.",
    ),
    Way(
        "skill-swapped",
        "The skill changes at this very moment",
        before_doing(_new_version),
        note="For this recording a new version was installed between the yes and the doing.",
    ),
    # storing it
    Way("store-busy", "The file is busy", breaks("append_entry", BUSY)),
    Way("store-full", "The disk is full now", breaks("append_entry", FULL)),
    Way(
        "store-unclear",
        "It was saved, but no answer came",
        _saved_without_answer,
        note="For this recording the store saved the entry and then ran out of time.",
    ),
    Way(
        "already", "It's on the list already", lambda h: say(h, "shampoo is over", "k-1", "kitchen")
    ),
    Way("again", "The same message comes twice", say),
    Way("undone", "It was undone, and arrives again", _undone),
    # the way back
    Way(
        "only-light",
        "The patch has only a light",
        lambda h: h.socket("bathroom", hello(["mic", "light"])),
    ),
    Way(
        "answer-lost",
        "The answer is lost on the way back",
        say,
        note="The first message was handled and its answer never arrived. The patch sends the same message again.",
    ),
]


def _timed(way: Way) -> dict[str, float]:
    """How long each machine took, without anybody watching: the middle of many tries, in microseconds."""
    found: dict[str, list[float]] = {}
    for _ in range(MEASURED):
        house = fresh()
        way.prepare(house)
        rt, took, inner = house.rt, {}, []
        clocked = [
            (rt.front_door, "verify", "doorkeeper"),
            (rt.registry, "offered_on", "librarian"),
            (rt.planner, "plan", "interpreter"),
            (rt.gate, "decide", "officer"),
            (rt.undo_notes, "note", "undoclerk"),
            (rt.runner, "run", "operator"),
            (rt.records, "add", "keeper"),
            (house.store, "append_entry", "vault"),
            (wire, "_dispatch_text", "checker"),
            (runtime, "phrase_answer", "wordsmith"),
            (runtime, "deliver", "announcer"),
            (rt, "_run_pipeline", "dispatcher"),
        ]
        real = [(owner, name, getattr(owner, name)) for owner, name, _ in clocked]
        for owner, name, machine in clocked:
            setattr(owner, name, _clock(getattr(owner, name), machine, took, inner))
        try:
            way.work(house)
        finally:
            for owner, name, function in real:
                setattr(owner, name, function)
        for machine, spent in took.items():
            found.setdefault(machine, []).append(spent)
    return {machine: round(statistics.median(all_) / 1000, 1) for machine, all_ in found.items()}


def _clock(function: Callable, machine: str, took: dict[str, float], inner: list[int]) -> Callable:
    def call(*args: object, **more: object) -> object:
        start = time.perf_counter_ns()
        inner.append(0)
        try:
            return function(*args, **more)
        finally:
            spent = time.perf_counter_ns() - start
            took[machine] = took.get(machine, 0) + spent - inner.pop()
            if inner:
                inner[-1] += spent

    return call


def _way(way: Way, *, timed: bool) -> dict:
    seen = {}
    try:
        house = fresh()
        way.prepare(house)
        says = {"at": "bathroom", "says": SAYS}
        seen = watch(house, says, lambda: way.work(house))
        seen = json.loads(json.dumps(seen)) | {"us": _timed(way) if timed else {}}
    except Exception as error:
        if not WATCHED.keep_errors:
            raise
        seen = {"broken": f"{type(error).__name__}: {error}"}
    return {"id": way.id, "title": way.title, "note": way.note, **seen}


def routes(*, timed: bool = True) -> list[dict]:
    """Record every way. Timing takes most of the seconds, so a check leaves it out."""
    return [_way(way, timed=timed) for way in WAYS]

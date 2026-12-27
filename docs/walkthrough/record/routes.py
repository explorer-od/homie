"""One sentence and every way it can go: “Shampoo is over” at the bathroom patch, in a fresh home each time."""

import json
from collections.abc import Callable
from dataclasses import dataclass

from docs.walkthrough.record.house import (
    HOME,
    PATCHES,
    WATCHED,
    House,
    hello,
    item,
    made,
    request,
    new_house,
    watch,
)
from harness.ports.errors import PortTimeoutError, StorageFullError

SAYS = "Shampoo is over"
BATHROOM = PATCHES["bathroom"]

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
    house = new_house(engine=False)
    house.pair("bathroom", BATHROOM)
    house.pair("kitchen", PATCHES["kitchen"])
    house.pair("lamp", ["mic", "light"])
    house.pair("phone", ["mic", "screen"], approver=True)
    house.add_skill(item("lists"))
    house.socket("bathroom", hello(BATHROOM))
    house.clock.advance(60)
    return house


def adds(name: str, pattern: str, **more: str) -> dict:
    """Another skill that adds to the list."""
    facts = {
        "collection": "shopping",
        "undo": "yes",
        "about": "home",
        "effect": "changes",
        "leaves": "no",
    }
    replies = {"reply_done": "Done: {entry}.", "reply_exists": "{entry} is there already."}
    return made(name, pattern, "collection.add", replies=replies, **{**facts, **more})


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
    house.tamper("homie.lists", "Household Lists", "Household Listz")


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
    Way("skill-changed", "The skill's file was changed", _tamper),
    Way(
        "no-mic",
        "The skill needs a part that's broken",
        lambda h: h.socket("bathroom", hello(["speaker", "light"])),
    ),
    Way(
        "bad-pattern",
        "Another skill has a broken phrase",
        lambda h: h.add_skill(adds("made.broken", "add (?P<entry>.+")),
    ),
    # the words
    Way(
        "unknown", "No phrase fits this sentence", work=lambda h: say(h, "The shampoo smells nice")
    ),
    Way(
        "two-match",
        "Two skills know it",
        lambda h: h.add_skill(adds("made.twin", OVER)),
    ),
    Way("question", "It's a question", work=lambda h: say(h, "Shampoo is over?")),
    Way("too-long", "The name is far too long", work=lambda h: say(h, f"Sham{'poo' * 70} is over")),
    # permission
    Way(
        "needs-yes",
        "It needs a person's yes",
        instead_of_lists(adds("made.outside", OVER, kind="mcp")),
    ),
    Way(
        "private",
        "It's private",
        instead_of_lists(adds("made.private", OVER, about="person")),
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


def _way(way: Way) -> dict:
    seen = {}
    try:
        house = fresh()
        way.prepare(house)
        says = {"at": "bathroom", "says": SAYS}
        seen = watch(house, says, lambda: way.work(house))
        seen = json.loads(json.dumps(seen))
    except Exception as error:
        if not WATCHED.keep_errors:
            raise
        seen = {"broken": f"{type(error).__name__}: {error}"}
    return {"id": way.id, "title": way.title, "note": way.note, **seen}


def routes() -> list[dict]:
    """Record every way."""
    return [_way(way) for way in WAYS]

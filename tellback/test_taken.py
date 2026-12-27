"""What is kept of a value: plain data, cut short, and never a secret."""

import inspect
from dataclasses import dataclass, field

import pytest
from pydantic import BaseModel

from tellback.taken import BIG, DEEPEST, LONGEST, MASK, Taken


@dataclass
class Cup:
    """Something to drink from."""

    tea: str
    sugar: int = 0
    leaves: list[str] = field(default_factory=list[str])


class Order(BaseModel):
    """What somebody wants."""

    cups: int


def test_plain_values_stay_and_long_ones_are_cut() -> None:
    taken = Taken()
    assert taken.plain({"a": [1, None, True, 2.5], "b": {"c", "b"}}) == {
        "a": [1, None, True, 2.5],
        "b": ["b", "c"],
    }
    assert taken.plain("x" * (LONGEST + 1)) == "x" * LONGEST + "…"


def test_an_object_is_told_by_the_names_that_its_class_gives() -> None:
    taken = Taken()
    assert taken.plain(Cup("green", 1)) == {
        "$type": "Cup",
        "tea": "green",
        "sugar": 1,
        "leaves": [],
    }
    assert taken.plain(Order(cups=2)) == {"$type": "Order", "cups": 2}
    assert taken.plain(OSError("no room")) == {"$type": "OSError", "says": "no room"}
    assert taken.plain(Cup) == {"$type": "type"}


def test_of_a_big_object_inside_another_only_the_simple_values_stay() -> None:
    big = Cup("green", 1, ["leaf"] * BIG)
    told = Taken().plain({"cup": big})
    assert told == {"cup": {"$type": "Cup", "tea": "green", "sugar": 1}}


def test_what_lies_too_deep_is_only_named() -> None:
    deep: object = 1
    for _ in range(DEEPEST + 2):
        deep = [deep]
    told = Taken().plain(deep)
    for _ in range(DEEPEST + 1):
        assert isinstance(told, list)
        (told,) = told
    assert told == {"$type": "list"}


def test_a_secret_is_known_by_its_name_and_hidden_everywhere(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SHOP_API_KEY", "canary-1")
    taken = Taken()
    assert taken.text("the key is canary-1") == f"the key is {MASK}"
    assert taken.plain({"authorization": "Bearer canary-2"}) == {"authorization": MASK}
    assert taken.plain('{"password": "canary-3"}', "body") == f'{{"password": "{MASK}"}}'
    assert taken.plain("{not json", "body") == "{not json"
    before = {"said": ["canary-2", 3], "wrote": "canary-3"}
    assert taken.hidden(before) == {"said": [MASK, 3], "wrote": MASK}
    assert taken.plain({"password": "tea"}) == {"password": "tea"}  # too short to be a key


class Shelf:
    """Keeps things for later."""

    def __init__(self) -> None:
        self.cups, self.names, self.open = [1, 2], {"a": 1}, True
        self.label = "private words"

    def look(self) -> dict[str, object]:
        """Say what the recorder sees of this object."""
        frame = inspect.currentframe()
        assert frame
        return Taken.state(frame)


def test_the_state_of_an_object_is_counted_not_copied() -> None:
    assert Shelf().look() == {"cups": 2, "names": 1, "open": True}

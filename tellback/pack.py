"""Makes the data of a page small: what is the same twice is written once.

A recording says the same thing many times: the same skill goes through ten functions. In the packed
form {"$": 3} stands for the fourth thing in the pool, and {"$k": names, "$v": rows} for a list of
things that all have the same names.
"""

from collections import Counter
from typing import Any

from tellback.data import Data

SHORT = 24
"""A text up to this long is written where it stands."""
ROWS = 4


class Packer:
    """Finds what is the same in one value, from the inside out."""

    def __init__(self) -> None:
        self.ids: dict[tuple[Any, ...], int] = {}
        self.nodes: list[object] = []
        self.seen: Counter[int] = Counter()

    def look(self, value: object) -> object:
        """A number for each text, list and table, the same for the same."""
        if isinstance(value, dict):
            keys = tuple(value)
            inner = [self.look(v) for v in value.values()]
        elif isinstance(value, list):
            keys, inner = None, [self.look(v) for v in value]
        elif isinstance(value, str) and len(value) > SHORT:
            keys, inner = value, []
        else:
            return (type(value).__name__, value)
        number = self.ids.setdefault((type(value).__name__, keys, *inner), len(self.nodes))
        if number == len(self.nodes):
            self.nodes.append((value, keys, inner))
        self.seen[number] += 1
        return number

    def whole(self, value: object) -> Data:
        """The packed form of a value."""
        first = self.look(value)
        self.place: dict[int, int] = {}
        pool = []
        for number, (_, keys, inner) in enumerate(self.nodes):
            if self.seen[number] > 1 and (inner or isinstance(keys, str)):
                pool.append(self.written(number))
                self.place[number] = len(pool) - 1
        return {"pool": pool, "all": self.at(first)}

    def at(self, number: object) -> object:
        """What stands in a place: the thing itself, or where it is in the pool."""
        if isinstance(number, tuple):
            return number[1]
        return {"$": self.place[number]} if number in self.place else self.written(number)

    def written(self, number: int) -> object:
        """One text, list or table, with what is inside it."""
        value, keys, inner = self.nodes[number]
        if isinstance(value, str):
            return value
        if keys is not None:
            return {k: self.at(x) for k, x in zip(keys, inner, strict=True)}
        same = {self.nodes[x][1] if isinstance(x, int) else None for x in inner}
        if len(inner) >= ROWS and len(same) == 1 and isinstance(next(iter(same)), tuple):
            rows = [[self.at(x) for x in self.nodes[i][2]] for i in inner]
            return {"$k": list(next(iter(same))), "$v": rows}
        return [self.at(x) for x in inner]


def pack(value: object) -> Data:
    """Write what is the same twice only once."""
    return Packer().whole(value)


def unpack(packed: Data) -> object:
    """The value again, as it was."""
    pool: list[object] = []

    def opened(x: object) -> object:
        if isinstance(x, list):
            return [opened(v) for v in x]
        if not isinstance(x, dict):
            return x
        if "$" in x:
            return pool[x["$"]]
        if "$k" in x:
            return [dict(zip(x["$k"], map(opened, row), strict=True)) for row in x["$v"]]
        return {k: opened(v) for k, v in x.items()}

    pool.extend(opened(one) for one in packed["pool"])
    return opened(packed["all"])

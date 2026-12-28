"""Makes the data of a page small: what is the same twice is written once.

A recording says the same thing many times: the same skill goes through ten functions. In the packed
form {"$": 3} stands for the fourth thing in the pool, and {"$k": names, "$v": rows} for a list of
things that all have the same names.
"""

from collections import Counter
from typing import Any

from tellback.data import Data, is_list, is_table

SHORT = 24
"""A text up to this long is written where it stands."""
ROWS = 4


class Packer:
    """Finds what is the same in one value, from the inside out."""

    def __init__(self) -> None:
        self.ids: dict[tuple[Any, ...], int] = {}
        self.nodes: list[tuple[object, Any, list[Any]]] = []
        self.seen: Counter[int] = Counter()

    def look(self, value: object) -> object:
        """A number for each text, list and table, the same for the same."""
        if is_table(value):
            keys: Any = tuple(value)
            inner = [self.look(v) for v in value.values()]
        elif is_list(value):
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
        pool: list[Any] = []
        for number, (_, keys, inner) in enumerate(self.nodes):
            if self.seen[number] > 1 and (inner or isinstance(keys, str)):
                pool.append(self.written(number))
                self.place[number] = len(pool) - 1
        return {"pool": pool, "all": self.at(first)}

    def at(self, number: Any) -> object:
        """What stands in a place: the thing itself, or where it is in the pool."""
        if not isinstance(number, int):
            return number[1]
        return {"$": self.place[number]} if number in self.place else self.written(number)

    def written(self, number: int) -> object:
        """One text, list or table, with what is inside it."""
        value, keys, inner = self.nodes[number]
        if isinstance(value, str):
            return value
        if keys is not None:
            return {k: self.at(x) for k, x in zip(keys, inner, strict=True)}
        same: set[Any] = {self.nodes[x][1] if isinstance(x, int) else None for x in inner}
        if len(inner) >= ROWS and len(same) == 1 and isinstance(next(iter(same)), tuple):
            rows = [[self.at(x) for x in self.nodes[int(i)][2]] for i in inner]
            return {"$k": list(next(iter(same))), "$v": rows}
        return [self.at(x) for x in inner]


def pack(value: object) -> Data:
    """Write what is the same twice only once."""
    return Packer().whole(value)


def unpack(packed: Data) -> Any:
    """The value again, as it was."""
    pool: list[object] = []

    def opened(x: object) -> object:
        if is_list(x):
            return [opened(v) for v in x]
        if not is_table(x):
            return x
        if "$" in x:
            return pool[x["$"]]
        if "$k" in x:
            return [dict(zip(x["$k"], map(opened, row), strict=True)) for row in x["$v"]]
        return {k: opened(v) for k, v in x.items()}

    pool.extend(opened(one) for one in packed["pool"])
    return opened(packed["all"])

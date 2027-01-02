"""Looks in a run for what each of the six kinds of trouble leaves behind. It goes by no name.

A fact that is there proves nothing yet. A fact that is missing says that the trouble wasn't made.
"""

from collections import defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from tellback.child.sitecustomize import is_test
from tellback.data import Data

RUN = ".tellback/run.toml"
ROW, FEW, MUCH = 3, 1_000, 100_000
TWO = 2
type Line = list[Any]


@dataclass
class Call:
    """One time that a function ran."""

    worker: tuple[int, int]
    """The program and the thread."""
    asker: "Call | None"
    place: str
    names: dict[str, list[str]]
    limit: float | None
    things: int
    begin: float
    end: float = 0.0
    over: bool = False

    def named(self, wanted: list[str]) -> set[str]:
        """The values that this call got under some names."""
        return {value for name in wanted for value in self.names.get(name, [])}


@dataclass
class Run:
    """What one test did, in its own program and in those that it started."""

    programs: list[list[Line]]
    says: Data
    """What the project says about its names, in .tellback/run.toml."""
    saves: Data
    """The functions that change what is kept, in .tellback/types.toml."""
    calls: list[Call] = field(default_factory=list[Call])
    errors: list[Line] = field(default_factory=list[Line])
    stopped: list[Call] = field(default_factory=list[Call])

    def __post_init__(self) -> None:
        """Put the lines of each program together to calls."""
        for number, lines in enumerate(self.programs):
            self.read(number, lines)
        self.calls = [c for c in self.calls if self.counts(c.place)]

    @staticmethod
    def counts(place: str) -> bool:
        """Whether this is the project's own work: no test, and not only the reading of a file."""
        file, name = place.split("::")
        return not is_test(file) and name != "<module>"

    def read(self, number: int, lines: list[Line]) -> None:
        """One program. The first one is the test's own, which is never stopped halfway."""
        now: dict[tuple[int, int], Call] = {}
        last = 0.0
        for what, *more in lines:
            if what == "begin":
                last, thread, one, asker, place, names, limit, things = more
                call = Call((number, thread), now.get((thread, asker)), place, names, limit,
                            things, last)  # fmt: skip
                now[thread, one] = call
                self.calls.append(call)
            elif what == "end":
                last, thread, one, things = more
                if call := now.pop((thread, one), None):
                    call.end, call.over, call.things = last, True, max(call.things, things)
            elif what == "error":
                self.errors.append(more)
        for call in now.values():
            call.end = last
        if number and lines[-1:] != [["over"]]:
            self.stopped += [c for c in now.values() if self.counts(c.place)]

    # ---- the six kinds

    def at_once(self) -> str:
        """The function that most threads or programs were in, at one moment."""
        best, most = "", 1
        for place, calls in self.by_place():
            moments = sorted([(c.begin, 1, c.worker) for c in calls]
                             + [(c.end, 0, c.worker) for c in calls])  # fmt: skip
            inside: dict[tuple[int, int], int] = defaultdict(int)
            for _, begins, worker in moments:
                inside[worker] += 1 if begins else -1
                if (now := sum(x > 0 for x in inside.values())) > most:
                    best, most = place, now
        return f"{most} threads or programs were in {best} at the same time" if best else ""

    def broken_line(self) -> str:
        """An error from the system, or a program that ended in the middle."""
        for name, began, asked, by_hand in self.errors:
            if not (by_hand and began) and self.counts(asked):
                return f"{name} reached {asked}"
        if self.stopped:
            return f"a program was stopped in the middle of {self.stopped[-1].place}"
        return ""

    def many_steps(self) -> str:
        """How often something changed that is kept."""
        files, names = self.saves.get("files", []), self.saves.get("names", [])
        places = [c.place.split("::") for c in self.calls]
        times = sum(file in files and name.split(".")[-1] in names for file, name in places)
        return f"what is kept was changed {times} times" if times >= ROW else ""

    def shared(self) -> dict[str, list[Call]]:
        """The calls of each id that was used for two owners."""
        uses: dict[str, list[Call]] = defaultdict(list)
        for call in self.calls:
            for one in call.named(self.says.get("ids", [])):
                uses[one].append(call)
        return {one: calls for one, calls in uses.items() if self.owners(calls) >= TWO}

    def owners(self, calls: list[Call]) -> int:
        """For how many owners something was called."""
        return len({x for c in calls for x in c.named(self.says.get("owner", []))})

    def anothers_data(self) -> str:
        """An id that was used for two owners."""
        shared = len(self.shared())
        ids = {x for c in self.calls for x in c.named(self.says.get("ids", []))}
        return f"{shared} of {len(ids)} ids were used for two owners" if shared else ""

    def crossed(self) -> list[str]:
        """The functions that the test itself asked, with an id that was used for two owners."""
        calls = (c for calls in self.shared().values() for c in calls)
        return sorted({c.place for c in calls if not c.asker or not self.counts(c.asker.place)})

    def again(self) -> str:
        """An id that came to the same function twice, and not because one call passed it on."""
        ids, owner = self.says.get("ids", []), self.says.get("owner", [])
        seen: dict[tuple[str, str, frozenset[str]], int] = defaultdict(int)
        for call in self.calls:
            for one in call.named(ids):
                above = call.asker
                while above and one not in above.named(ids):
                    above = above.asker
                if not above:
                    seen[call.place, one, frozenset(call.named(owner))] += 1
        most = max(seen, key=lambda x: seen[x], default=None)
        if most is None or seen[most] < TWO:
            return ""
        return f"{most[0]} got the same id {seen[most]} times"

    def very_much(self) -> str:
        """A function that held very much and very little, each time within its own time limit."""
        for place, calls in self.by_place():
            timed = [c for c in calls if c.limit is not None and c.over]
            quick = all(c.end - c.begin <= (c.limit or 0) for c in timed)
            sizes = [c.things for c in timed]
            if timed and quick and min(sizes) <= FEW and max(sizes) >= MUCH:
                longest = max(c.end - c.begin for c in timed)
                return f"{place} held {max(sizes)} things and took {longest:.2f} s at most"
        return ""

    def by_place(self) -> Iterator[tuple[str, list[Call]]]:
        """The calls of each function."""
        places: dict[str, list[Call]] = defaultdict(list)
        for call in self.calls:
            places[call.place].append(call)
        yield from places.items()

    def owned(self) -> list[str]:
        """The functions that ran for two owners or more."""
        return [place for place, calls in self.by_place() if self.owners(calls) >= TWO]


LOOKS: dict[str, tuple[Callable[[Run], str], str]] = {
    "at once": (Run.at_once, "nothing ran at the same time"),
    "broken line": (
        Run.broken_line,
        "no error came from the system, and no program was stopped in the middle",
    ),
    "many steps": (Run.many_steps, f"what is kept was changed fewer than {ROW} times"),
    "another's data": (Run.anothers_data, "no id was used for two owners"),
    "very much": (
        Run.very_much,
        f"nothing held {MUCH} things, and {FEW} or fewer, within its own time limit",
    ),
    "again": (Run.again, "no id came to the same function twice"),
}
"""For each kind, how to look for it, and what to say when it isn't there."""

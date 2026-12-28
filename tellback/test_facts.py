"""What each kind of trouble leaves behind in a run, from lines as the watching writes them."""

from typing import Any

from tellback.data import Data
from tellback.facts import LOOKS, Run

SAYS: Data = {"owner": ["guest"], "ids": ["order"], "limit": ["within"]}
SAVES: Data = {"files": ["till.py"], "names": ["add"]}
ADD, READ = "till.py::Till.add", "till.py::Till.read"

type Line = list[Any]


def call(
    at: float, place: str, *, thread: int = 1, one: int = 1, asker: int = 0, **names: str
) -> Line:
    """A call begins."""
    return ["begin", at, thread, one, asker, place, {k: [v] for k, v in names.items()}, 2.0, 1]


def end(at: float, *, thread: int = 1, one: int = 1, things: int = 1) -> Line:
    """A call ends."""
    return ["end", at, thread, one, things]


def seen(kind: str, *programs: list[Line]) -> str:
    """What a run shows of one kind."""
    return LOOKS[kind][0](Run([*programs], SAYS, SAVES))


def test_a_function_is_in_two_programs_at_once_or_one_after_the_other() -> None:
    first, second = [call(1, ADD), end(3)], [call(2, ADD), end(4), ["over"]]
    assert (
        seen("at once", [], first, second)
        == f"2 threads or programs were in {ADD} at the same time"
    )
    assert not seen("at once", [], first, [call(3, ADD), end(4), ["over"]])


def test_a_function_that_calls_itself_is_not_two_at_once() -> None:
    assert not seen("at once", [call(1, ADD), call(2, ADD, one=2), end(3, one=2), end(4)])


def test_what_only_the_test_or_the_reading_of_a_file_does_is_left_out() -> None:
    for place in ("test_till.py::pour", "conftest.py::pour", "till.py::<module>"):
        assert not seen("at once", [], [call(1, place), end(3)], [call(2, place), end(4)])
        assert not seen("broken line", [], [call(1, place)])
        assert not seen("broken line", [["error", "TimeoutError", "", place, False]])


def test_an_error_counts_when_nobody_wrote_it_into_the_project() -> None:
    assert seen("broken line", [["error", "OSError", ADD, ADD, False]]) == f"OSError reached {ADD}"
    assert seen("broken line", [["error", "TimeoutError", "", ADD, True]])  # a library raised it
    assert not seen("broken line", [["error", "OSError", ADD, ADD, True]])


def test_a_program_that_ends_by_itself_was_not_stopped() -> None:
    stopped = [call(1, ADD), call(2, READ, one=2, asker=1), end(3, one=2)]
    assert seen("broken line", [], stopped) == f"a program was stopped in the middle of {ADD}"
    assert not seen("broken line", [], [*stopped, ["over"]])
    assert not seen("broken line", [], [*stopped, end(4)])
    assert not seen("broken line", stopped)  # the test's own program goes on


def test_an_id_that_one_call_passes_on_to_the_next_came_once() -> None:
    passed = [
        call(1, READ, guest="ann", order="o1"),
        call(2, ADD, one=2, asker=1),
        call(3, READ, one=3, asker=2, guest="ann", order="o1"),
    ]
    assert not seen("again", passed)
    again = [*passed, end(4, one=3), end(5, one=2), end(6), call(7, READ, guest="ann", order="o1")]
    assert seen("again", again) == f"{READ} got the same id 2 times"


def test_an_id_that_comes_from_another_owner_did_not_come_again() -> None:
    two = [call(1, ADD, guest="ann", order="o1"), end(2), call(3, ADD, guest="bob", order="o1")]
    assert not seen("again", two)
    run = Run([two], SAYS, SAVES)
    assert (run.owned(), run.crossed()) == ([ADD], [ADD])


def test_only_what_the_test_itself_asked_was_crossed() -> None:
    lines = [
        call(1, "test_till.py::test_it", one=9),
        call(2, READ, asker=9, guest="ann", order="o1"),
        call(3, ADD, one=2, asker=1, guest="bob", order="o1"),
    ]
    assert Run([lines], SAYS, SAVES).crossed() == [READ]


def test_very_much_has_to_end_in_its_own_time() -> None:
    few, much = [call(1, READ), end(1.1)], [call(2, READ), end(3.5, things=100_000)]
    assert seen("very much", [*few, *much]) == f"{READ} held 100000 things and took 1.50 s at most"
    assert not seen("very much", much)  # and never with little
    assert not seen("very much", [*few, call(2, READ), end(4.5, things=100_000)])
    assert not seen("very much", [*few, call(2, READ, one=3)])
    assert not seen("very much", [["begin", 1, 1, 1, 0, READ, {}, None, 100_000], end(1.1)])


def test_an_end_whose_begin_nobody_saw_is_nothing() -> None:
    assert Run([[end(1)]], SAYS, SAVES).calls == []


def test_a_project_that_says_nothing_about_its_names_shows_less() -> None:
    lines = [call(1, ADD, guest="ann", order="o1"), end(2)] * 3
    shows = {kind: look(Run([lines], {}, {})) for kind, (look, _) in LOOKS.items()}
    assert set(shows.values()) == {""}

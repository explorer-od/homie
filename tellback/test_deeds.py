"""The program that notes what each function does, seen here with functions made for it."""

import errno
import json
import os
import runpy
import sys
from collections.abc import Callable
from pathlib import Path
from types import CodeType, FunctionType
from typing import Any

import pytest

from tellback.deeds import sitecustomize as deeds

SAYS = {"owner": ["guest"], "ids": ["order"], "limit": ["within"], "breaks": ["LookupError"]}
type Line = list[Any]


class Order:
    """Something that a call is given, with names of its own."""

    def __init__(self, order: str) -> None:
        self.order = order


@pytest.fixture
def watch(tmp_path: Path) -> deeds.Deeds:
    """A watcher that keeps its lines."""
    one = deeds.Deeds(str(tmp_path), str(tmp_path), SAYS)
    one.keep()
    return one


def kept(watch: deeds.Deeds) -> list[Line]:
    """What it noted so far."""
    return watch.kept or []


def made(folder: Path, name: str, text: str) -> Callable[..., Any]:
    """The first function of a file, as if the project had it."""
    code = compile(text, str(folder / name), "exec")
    inner = next(c for c in code.co_consts if isinstance(c, CodeType))
    return FunctionType(inner, {"__builtins__": __builtins__})


def test_a_call_is_noted_with_whom_it_is_for(watch: deeds.Deeds, tmp_path: Path) -> None:
    text = "def add(self, guest, what, many, *, within):\n    return tell(add_code, 0)\n"
    text = text.replace("tell(add_code, 0)", "many[0](many[1], 0)")
    add = made(tmp_path, "till.py", text)
    add(None, "ann", Order("o1"), [watch.begins, add.__code__, 3], within=2)
    ((what, _, _, _, asker, place, names, limit, things),) = kept(watch)
    assert (what, asker, place) == ("begin", 0, "till.py::add")
    assert (names, limit, things) == ({"guest": ["ann"], "order": ["o1"]}, 2, 3)


def test_a_call_names_the_one_that_asked_for_it(watch: deeds.Deeds, tmp_path: Path) -> None:
    inner = made(tmp_path, "till.py", "def read(tell, code):\n    return tell(code, 0)\n")
    outer = made(tmp_path, "shop.py", "def sell(does, *given):\n    return id_of(), does(*given)\n")
    outer.__globals__["id_of"] = lambda: id(deeds.above(1))
    asked, _ = outer(inner, watch.begins, inner.__code__)
    assert kept(watch)[0][4] == asked


def test_an_answer_and_an_error_both_end_a_call(watch: deeds.Deeds, tmp_path: Path) -> None:
    code = made(tmp_path, "till.py", "def read():\n    pass\n").__code__
    assert watch.returns(code, 0, [1, 2]) is None
    watch.breaks(code, 0, ValueError())
    assert [(x[0], x[-1]) for x in kept(watch)] == [("end", 2), ("end", 0)]


@pytest.mark.parametrize("name", ["/usr/lib/x.py", ".venv/x.py", "lib/site-packages/x.py"])
def test_other_code_is_not_noted(watch: deeds.Deeds, tmp_path: Path, name: str) -> None:
    code = made(tmp_path, name, "def read():\n    pass\n").__code__
    assert watch.begins(code, 0) is sys.monitoring.DISABLE
    assert watch.returns(code, 0, 1) is sys.monitoring.DISABLE
    watch.breaks(code, 0, ValueError())
    assert kept(watch) == []


def raised(watch: deeds.Deeds, folder: Path, error: BaseException) -> list[Line]:
    """What is noted of an error that begins in a function of the project."""
    text = "def ask(error, tell, me):\n    try:\n        raise error\n"
    text += "    except BaseException as e:\n        tell(me[0], me[1], e)\n"
    ask = made(folder, "till.py", text)
    at = next(i for i, op in enumerate(ask.__code__.co_code)
              if i % 2 == 0 and deeds.dis.opname[op] == "RAISE_VARARGS")  # fmt: skip
    ask(error, watch.raises, (ask.__code__, at))
    return [x for x in kept(watch) if x[0] == "error"]


@pytest.mark.parametrize(
    ("error", "name"),
    [
        (OSError(errno.ENOSPC, "full"), "OSError"),
        (ConnectionResetError(), "ConnectionResetError"),
        (TimeoutError(), "TimeoutError"),
        (LookupError(), "LookupError"),
    ],
)
def test_an_error_of_a_broken_system_is_noted(
    watch: deeds.Deeds, tmp_path: Path, error: Exception, name: str
) -> None:
    place = "till.py::ask"
    assert raised(watch, tmp_path, error) == [["error", name, place, place, True]]


@pytest.mark.parametrize(
    "error", [FileNotFoundError(errno.ENOENT, "gone"), OSError(errno.ENOTTY, "no"), ValueError()]
)
def test_an_ordinary_answer_of_the_system_is_not(
    watch: deeds.Deeds, tmp_path: Path, error: Exception
) -> None:
    assert raised(watch, tmp_path, error) == []


def test_an_error_on_its_way_up_is_noted_once(watch: deeds.Deeds, tmp_path: Path) -> None:
    def deeper() -> None:
        raise TimeoutError

    with pytest.raises(TimeoutError) as caught:
        deeper()
    assert raised(watch, tmp_path, caught.value) == []


def test_an_error_that_the_project_has_no_part_in_is_not_noted(watch: deeds.Deeds) -> None:
    watch.raises(raised.__code__, 0, TimeoutError())
    assert kept(watch) == []


def test_another_program_writes_each_line_at_once(tmp_path: Path) -> None:
    watch = deeds.Deeds(str(tmp_path), str(tmp_path), SAYS)
    watch.tell("over")
    file = tmp_path / str(os.getpid())
    assert json.loads(file.read_text("utf-8")) == ["over"]
    os.close(watch.out)
    watch.tell("over")  # nowhere to write any more, and the program goes on
    assert len(file.read_text("utf-8").splitlines()) == 1


def test_a_program_that_a_test_starts_begins_to_watch_by_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    left: list[tuple[object, ...]] = []

    def later(*does: object) -> None:
        left.append(does)

    monkeypatch.setattr("atexit.register", later)
    monkeypatch.setenv(deeds.SETTINGS, json.dumps([str(tmp_path), str(tmp_path), SAYS]))
    names = runpy.run_path(deeds.__file__, run_name="sitecustomize")
    names["deeds"].off()
    assert sys.monitoring.get_events(deeds.TOOL) == 0
    assert left == [(names["deeds"].tell, "over")]

"""The program that notes which lines each test runs, here and in the programs that it starts."""

import os
import runpy
import sys
from pathlib import Path
from types import CodeType, FunctionType

import pytest

from tellback import reach
from tellback.child import sitecustomize as child
from tellback.reach import ranges
from tellback.test_support import Play, change

OTHER = '''
def pour(cups):
    """Pour some cups."""
    if cups > 5:
        raise ValueError("too many")
    return open("prices.json").read()


if __name__ == "__main__":
    pour(1)
    pour(9)
'''


def test_lines_are_told_as_rows() -> None:
    assert ranges({3, 1, 2, 7}) == [1, 3, 7, 7]
    assert ranges(set()) == []


def test_each_test_tells_what_it_ran_here_and_in_other_programs(shop: Path, play: Play) -> None:
    (shop / "pot.py").write_text(OTHER.lstrip(), "utf-8")
    starts = "import subprocess, sys\n\n\ndef test_other():\n"
    starts += "    subprocess.run([sys.executable, 'pot.py'], capture_output=True)\n"
    starts += "    subprocess.run([sys.executable, '-c', ''], env={'PYTHONPATH': 'x'})\n"
    (shop / "test_pot.py").write_text(starts, "utf-8")
    sell, two, other = [x["reached"] for x in play(reach, "test_shop.py", "test_pot.py")]
    assert sell["test"] == "test_shop.py::test_too_many"
    assert ["shop.py", "sell"] in two["asked"]
    assert ["shop.py", "keep"] not in two["asked"]  # the shop asks for it, not the test
    assert "prices.json" in two["used"]
    assert not two["elsewhere"]
    assert other["elsewhere"] == {"pot.py": [1, 1, 3, 5, 8, 10]}
    assert other["failed"] == [
        ["pot.py", "<module>", "ValueError"],
        ["pot.py", "pour", "ValueError"],
    ]
    assert "prices.json" in other["used"]
    assert not other["ran"]


def test_a_test_that_can_not_begin_is_told_once(shop: Path, play: Play) -> None:
    broken = "import pytest\n\n\n@pytest.fixture\ndef tea():\n    raise OSError('no tea')\n"
    (shop / "conftest.py").write_text(broken, "utf-8")
    change(shop / "test_shop.py", "def test_two():", "def test_two(tea):")
    (one,) = play(reach, "test_shop.py::test_two")
    assert (one["reached"]["result"], one["reached"]["ran"]) == ("failed", {})


def test_it_starts_as_a_program_of_its_own(shop: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(shop)
    monkeypatch.setattr(sys, "argv", ["reach", str(shop), "nothing_here.py"])
    monkeypatch.delitem(sys.modules, "tellback.reach")
    with pytest.raises(SystemExit) as stopped:
        runpy.run_module("tellback.reach", run_name="__main__")
    assert stopped.value.code == pytest.ExitCode.USAGE_ERROR


# ---- what a program that a test started does, seen here


def code_of(root: Path, name: str) -> CodeType:
    """The code of a file, as Python has it when it runs there."""
    return compile("def pour():\n    pass\n", str(root / name), "exec")


def begins(watch: child.Watch, code: CodeType) -> object:
    """Python tells of a function that begins from inside that function."""
    return watch.begins(code, 0)


def test_a_line_is_noted_once_and_written_down_at_once(tmp_path: Path) -> None:
    file = tmp_path / "noted"
    out = os.open(file, os.O_CREAT | os.O_APPEND | os.O_WRONLY)
    watch, code = child.Watch(str(tmp_path), out), code_of(tmp_path, "pot.py")
    assert watch.line(code, 2) is sys.monitoring.DISABLE
    assert begins(watch, code) is None
    watch.fails(code, 0, ValueError("too many"))
    watch.fails(code, 0, ValueError("again"))
    watch.opens("open", (str(tmp_path / "tea.txt"),))
    watch.opens("open", (str(tmp_path / "tea.txt"),))
    os.close(out)
    watch.out = 0
    assert watch.lines == {"pot.py": {2}}
    assert watch.asked == {("pot.py", "<module>")}
    told = [x.split("\t") for x in file.read_text("utf-8").splitlines()]
    assert ["line", "pot.py", "2"] in told
    assert told.count(["fail", "pot.py", "<module>", "ValueError"]) == 1
    assert told.count(["open", "tea.txt"]) == 1


@pytest.mark.parametrize(
    "name", ["test_pot.py", ".venv/pot.py", "lib/site-packages/pot.py", "/x.py"]
)
def test_only_the_code_of_the_project_counts(tmp_path: Path, name: str) -> None:
    watch, code = child.Watch(str(tmp_path)), code_of(tmp_path, name)
    assert begins(watch, code) is sys.monitoring.DISABLE
    watch.line(code, 1)
    watch.fails(code, 0, ValueError())
    assert not watch.lines
    assert not watch.failed


def test_a_function_that_the_program_calls_itself_was_not_asked_by_a_test(tmp_path: Path) -> None:
    watch, names = child.Watch(str(tmp_path)), dict[str, object]()
    inner = "def asks(begins, watch, code):\n    return begins(watch, code)\n"
    FunctionType(compile(inner, str(tmp_path / "shop.py"), "exec"), names)()
    asks = names["asks"]
    assert callable(asks)
    asks(begins, watch, code_of(tmp_path, "pot.py"))
    assert not watch.asked
    watch.line(code_of(tmp_path, "pot.py"), 1)
    assert watch.lines == {"pot.py": {1}}


def test_a_file_is_named_as_the_project_names_it(tmp_path: Path) -> None:
    root = f"{tmp_path}/"
    here = [
        ("shop.py", "shop.py"),
        ("tea/green.txt", "tea/green.txt"),
        ("tea/__pycache__/pot.cpython-313.pyc", "tea/pot.py"),
        ("__pycache__/pot.cpython-313.pyc", "pot.py"),
        (".git/index", ""),
    ]
    assert [child.source(root + given, root) for given, _ in here] == [told for _, told in here]
    assert child.source(f"{root}shop.py".encode(), root) == "shop.py"
    assert child.source("/etc/hosts", root) == ""
    assert child.source(child.__file__, f"{Path(child.__file__).parents[2]}/") == ""
    assert child.source(7, root) == ""
    assert child.source("", root) == ""


def test_folders_that_python_looks_through_itself_do_not_count(tmp_path: Path) -> None:
    root = f"{tmp_path}/"
    (tmp_path / "tea").mkdir()

    def noted(event: str, args: tuple[object, ...]) -> str:
        return child.looks(event, args, root)

    assert noted("os.listdir", (f"{root}tea",)) == "tea"
    assert noted("os.listdir", ()) == ""
    assert noted("socket.connect", (f"{root}tea",)) == ""
    frozen = "def asks(looks, given):\n    def hook():\n        return looks(*given)\n"
    code = compile(f"{frozen}    return hook()\n", "<frozen importlib>", "exec")
    names: dict[str, object] = {}
    FunctionType(code, names)()
    asks = names["asks"]
    assert callable(asks)
    assert asks(child.looks, ("os.listdir", (f"{root}tea",), root)) == ""


def test_a_program_that_a_test_starts_begins_to_watch_by_itself(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(child.FOLDER, str(tmp_path))
    monkeypatch.setenv(child.ROOT, str(tmp_path))
    runpy.run_path(child.__file__, run_name="sitecustomize")
    sys.monitoring.set_events(child.TOOL, 0)
    assert "line\t" not in (tmp_path / str(os.getpid())).read_text("utf-8")

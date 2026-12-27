"""The program that plays tests and tells what happens, run here and not in a program of its own."""

import importlib.util
import io
import logging
import runpy
import subprocess
import sys
import threading
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

from tellback import reach, record
from tellback.data import Data
from tellback.test_support import Play, Watched, change


def test_playing_tests_leaves_everything_around_it_as_it_was(play: Play) -> None:
    def around() -> list[object]:
        root = logging.getLogger()
        trace = [sys.gettrace(), threading.gettrace(), sys.pycache_prefix]
        return [*trace, [*sys.path], [*root.handlers], subprocess.Popen.__init__]

    def mine(*_: object) -> None:
        """Watch, as a debugger does."""

    was, others = sys.gettrace(), threading.gettrace()
    threading.settrace(mine)
    before = around()
    for program in (record, reach):
        assert len(play(program, "test_shop.py")) > 1
        after = around()
        sys.settrace(was)
        assert after == before
    threading.settrace(others)


GIVEN = {"cups": 2, "sugar": True}
PROGRAM = """
import asyncio
from types import SimpleNamespace

LIMIT = 3


class Pot:
    def __init__(self):
        self.cups = 0

    def pour(self, cups, *, sugar=False):
        if cups > LIMIT and self.cups == 0 and unknown.thing:
            raise ValueError("too many, password=canary-1")
        self.cups += cups
        return self.told(cups)

    def told(self, cups):
        say(f"poured {cups}")
        return [c for c in range(cups)]


def nested(cup, deep):
    if len(cup.maker.name) > deep.x and items[0] and cup.maker.gone:
        return print
    return cup


def fails():
    if gone:
        pass


async def drink():
    await asyncio.sleep(0)
    return "drunk"


def runs(does):
    exec(does)
"""


@pytest.fixture
def program(tmp_path: Path) -> ModuleType:
    """A program of one file, loaded as Python loads any file."""
    file = tmp_path / "pot.py"
    file.write_text(PROGRAM, "utf-8")
    spec = importlib.util.spec_from_file_location("pot", file)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def watched(root: Path, module: ModuleType, does: str) -> list[Data]:
    """What the recorder keeps while this runs."""
    recorder = record.Recorder(root)
    recorder.on = True
    watch = Watched(recorder.called)
    vars(module)["say"] = lambda text: watch.here(recorder.printed, f"{text}\n")

    def run() -> None:
        vars(module)["runs"](does)

    watch.run(run)
    record.INSIDE.set(None)
    return recorder.calls[1:]  # without the one that runs these words


def test_a_call_is_kept_with_what_it_got_looked_at_ran_and_gave(
    tmp_path: Path, program: ModuleType
) -> None:
    pour, told = watched(tmp_path, program, "Pot().pour(2, sugar=True)")
    assert (pour["fn"], pour["file"], pour["args"]) == (
        "Pot.pour",
        "pot.py",
        {"cups": 2, "sugar": True},
    )
    assert [v["values"] for v in pour["saw"].values()] == [{"cups": 2, "LIMIT": 3, "self.cups": 0}]
    assert (pour["was"], pour["now"]) == ({"cups": 0}, {"cups": 2})
    assert (told["parent"], told["result"]) == (pour["n"], [0, 1])
    assert [x["line"] for x in told["log"]] == ["poured 2"]
    assert not pour["log"]


def test_an_error_is_kept_without_its_secrets(tmp_path: Path, program: ModuleType) -> None:
    (call,) = watched(tmp_path, program, "try: fails()\nexcept NameError: pass")
    assert call["raised"] == {"$type": "NameError", "says": "name 'gone' is not defined"}
    assert "result" not in call


def test_a_call_that_waits_is_one_call(tmp_path: Path, program: ModuleType) -> None:
    (call,) = watched(tmp_path, program, "asyncio.run(drink())")
    assert (call["fn"], call["result"]) == ("drink", "drunk")


def test_what_a_call_can_not_show_is_left_out(tmp_path: Path, program: ModuleType) -> None:
    (call,) = watched(tmp_path, program, "try: Pot().pour(9)\nexcept NameError: pass")
    assert [set(v["values"]) for v in call["saw"].values()] == [{"cups", "LIMIT", "self.cups"}]


def test_only_the_files_of_the_project_are_kept(tmp_path: Path, program: ModuleType) -> None:
    recorder = record.Recorder(tmp_path / "elsewhere")
    recorder.on = True
    Watched(recorder.called).run(vars(program)["Pot"])
    assert not recorder.calls


LOGS = """
[logs]
files = "*/shop.log"
written_by = "note"
"""
WRITES = '''
import json
import logging
import subprocess
import sys
from pathlib import Path

FILE = Path(__file__).with_name("shop.log")


def note(line):
    """Write a line of the log to a file, and one elsewhere."""
    if not line.get("lost"):
        with open(FILE, "a") as file:
            file.write(json.dumps({k: v for k, v in line.items() if k != "$type"}) + "\\n")


def told():
    """Say it in every way that a program has."""
    note({"$type": "Line", "tea": "green"})
    note({"$type": "Line", "tea": "black", "lost": True})
    logging.getLogger("shop").warning("low on tea")
    print("a cup")
    print("to nobody", file=sys.stderr)
    subprocess.run(["true"])
'''


def test_each_line_of_the_log_goes_to_the_call_that_wrote_it(shop: Path, play: Play) -> None:
    (shop / "shop.log").write_text("from before\n", "utf-8")
    change(shop / ".tellback/types.toml", "[saves]", f"{LOGS}[saves]")
    (shop / "notes.py").write_text(WRITES, "utf-8")
    test = "from notes import told\n\n\ndef test_told():\n    told()\n"
    (shop / "test_notes.py").write_text(test, "utf-8")
    told, kept, lost = play(record, "test_notes.py")[-1]["done"]["calls"]
    assert [x["line"] for x in kept["log"]] == ['{"tea": "green"}']
    assert not lost["log"]  # it isn't in the file, so nothing is said about it
    assert [x["line"] for x in told["log"]] == ["WARNING low on tea", "a cup"]
    assert told["gaps"] == ["true"]


def test_a_failed_test_tells_why(shop: Path, play: Play) -> None:
    change(shop / "test_shop.py", "== 4", "== 5")
    done = play(record, "test_shop.py")[-1]["done"]
    assert (done["result"], done["why"]) == ("failed", "assert 4 == 5")


def test_a_test_that_can_not_begin_is_told_too(shop: Path, play: Play) -> None:
    broken = "import pytest\n\n\n@pytest.fixture\ndef tea():\n    raise OSError('no tea')\n"
    (shop / "conftest.py").write_text(broken, "utf-8")
    change(shop / "test_shop.py", "def test_two():", "def test_two(tea):")
    done = play(record, "test_shop.py::test_two")[-1]["done"]
    assert (done["result"], done["why"], done["calls"]) == ("failed", "OSError: no tea", [])


def test_a_long_test_says_where_it_is(shop: Path, play: Play) -> None:
    slow = "import time\n\n\ndef slow():\n    time.sleep(0.1)\n    after()\n\n\n"
    slow += "def after():\n    pass\n"
    (shop / "slow.py").write_text(slow, "utf-8")
    test = "from slow import slow\n\n\ndef test_slow():\n    slow()\n"
    (shop / "test_slow.py").write_text(test, "utf-8")
    where = [x for x in play(record, "test_slow.py") if "at" in x]
    assert [(x["at"], x["fn"]) for x in where] == [("slow.py", "after")]


def test_a_check_keeps_the_values_that_it_can_reach(tmp_path: Path, program: ModuleType) -> None:
    vars(program)["cup"] = SimpleNamespace(maker=SimpleNamespace(name="Ada"))
    (call,) = watched(tmp_path, program, "nested(cup, SimpleNamespace(x=9))")
    assert [v["values"] for v in call["saw"].values()] == [{"cup.maker.name": "Ada", "deep.x": 9}]


def test_a_slow_program_says_where_it_is(
    tmp_path: Path, program: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    out = io.StringIO()
    monkeypatch.setattr(record, "OUT", out)
    monkeypatch.setattr(record, "BEAT", 0)
    watched(tmp_path, program, "Pot()")
    assert '"fn": "runs"' in out.getvalue()


def test_what_leaves_the_program_is_noted_with_the_call(tmp_path: Path) -> None:
    (tmp_path / ".tellback").mkdir()
    (tmp_path / ".tellback/types.toml").write_text(LOGS, "utf-8")
    recorder, call = record.Recorder(tmp_path), {"gaps": [], "log": []}
    recorder.left("subprocess.Popen", ("/bin/true",))  # nobody watches yet
    recorder.on = True
    recorder.left("subprocess.Popen", ("/bin/true",))  # no call asked for it
    record.INSIDE.set(call)
    recorder.left("subprocess.Popen", ("/bin/true",))
    recorder.left("os.fork", ())
    recorder.left("open", (str(tmp_path / "shop.log"), "a"))
    recorder.left("open", (str(tmp_path / "prices.json"), "r"))
    record.Lines(recorder).emit(logging.makeLogRecord({"levelname": "INFO", "msg": "hot tea"}))
    record.INSIDE.set(None)
    assert call["gaps"] == ["true", "a copy of this program"]
    assert [x["line"] for x in call["log"]] == ["INFO hot tea"]
    assert recorder.used - {""} == {"shop.log", "prices.json"}
    assert [*recorder.logs] == [str(tmp_path / "shop.log")]


def test_whoever_watched_before_goes_on(tmp_path: Path) -> None:
    recorder, was = record.Recorder(tmp_path), (sys.gettrace(), threading.gettrace())
    recorder.on, recorder.watched = True, was
    recorder.stop()
    assert (sys.gettrace(), threading.gettrace(), recorder.on) == (*was, False)
    recorder.logged("said after the test")
    assert not recorder.calls


def test_a_check_that_held_is_kept_without_secrets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SHOP_PASSWORD", "canary-5")
    recorder = record.Recorder(tmp_path)
    recorder.pytest_assertion_pass(7, "word == said", "'canary-5' == 'canary-5'")
    held = {"line": 7, "says": "word == said", "saw": "'[redacted]' == '[redacted]'", "calls": 0}
    assert recorder.proved == [held]


def test_it_starts_as_a_program_of_its_own(shop: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(shop)
    monkeypatch.setattr(sys, "argv", ["record", str(shop), "nothing_here.py"])
    monkeypatch.delitem(sys.modules, "tellback.record")
    with pytest.raises(SystemExit) as stopped:
        runpy.run_module("tellback.record", run_name="__main__")
    assert stopped.value.code == pytest.ExitCode.USAGE_ERROR

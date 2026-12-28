"""The program that plays tests and tells which trouble each of them made."""

import os
import runpy
import sys
from pathlib import Path

import pytest

from tellback import happened
from tellback.data import Data
from tellback.test_shown import AGAIN, START, STOPPED
from tellback.test_support import Play


def told(tea: Path, play: Play, does: str) -> Data:
    """What is told of one test."""
    (tea / "test_till.py").write_text(START.lstrip().replace("{kind}", "again") + does, "utf-8")
    (one,) = play(happened, "test_till.py")
    return one["happened"]


def test_a_test_tells_what_it_did_and_no_value(tea: Path, play: Play) -> None:
    one = told(tea, play, AGAIN)
    assert (one["test"], one["result"]) == ("test_till.py::test_it", "passed")
    assert [k for k, v in one["seen"].items() if v] == ["again"]
    assert "ann" not in str(one)
    assert "o1" not in str(one)


def test_a_program_that_gets_its_own_settings_is_watched_too(tea: Path, play: Play) -> None:
    own = STOPPED.replace("check=False", 'check=False, env={"PYTHONPATH": "."}')
    seen = told(tea, play, own)["seen"]
    assert seen["broken line"] == "a program was stopped in the middle of till.py::stop"


def test_nothing_of_the_watching_stays(tea: Path, play: Play) -> None:
    before = dict(os.environ)
    told(tea, play, AGAIN)
    assert dict(os.environ) == before


def test_a_test_that_can_not_begin_is_told_once(tea: Path, play: Play) -> None:
    broken = "import pytest\n\n\n@pytest.fixture\ndef tmp_path():\n    raise OSError('no tea')\n"
    (tea / "conftest.py").write_text(broken, "utf-8")
    assert told(tea, play, AGAIN)["result"] == "failed"


def test_a_project_without_lists_of_its_own_can_be_played(shop: Path, play: Play) -> None:
    (shop / ".tellback/types.toml").unlink()
    sell, two = [x["happened"] for x in play(happened, "test_shop.py")]
    assert (sell["result"], two["result"]) == ("passed", "passed")
    assert not any(sell["seen"].values())


def test_it_starts_as_a_program_of_its_own(shop: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(shop)
    monkeypatch.setattr(sys, "argv", ["happened", str(shop), "nothing_here.py"])
    monkeypatch.delitem(sys.modules, "tellback.happened")
    with pytest.raises(SystemExit) as stopped:
        runpy.run_module("tellback.happened", run_name="__main__")
    assert stopped.value.code == pytest.ExitCode.USAGE_ERROR

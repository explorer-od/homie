"""One checkout, live: what a run used, what goes wrong with a run, and what a change does."""

import json
from pathlib import Path

import pytest

from tellback import live as module
from tellback.data import Data
from tellback.live import Live, does
from tellback.programs import git
from tellback.test_support import change, played, quiet, routes

TWO = "test_shop.py::test_two"


def test_only_what_python_runs_counts_as_a_change() -> None:
    code = b'"""Text."""\n\n\nclass Cup:\n    """More."""\n\n    size = 1\n'
    same = b'class Cup:\n    """Else."""  # a word\n    size = 1\n'
    assert does("a.md", b"# Words") == b"# Words"
    assert does("a.py", b"def (") == b"def ("  # it can't be read, so every letter counts
    assert b"size" in does("a.py", code)
    assert b"Else" not in does("a.py", same)


def test_a_folder_counts_by_the_names_in_it(shop: Path) -> None:
    (shop / "teas").mkdir()
    (shop / "teas/green.txt").write_text("fresh", "utf-8")
    live = Live(shop, quiet)
    was = live.print_of(["teas", ".git"])
    (shop / "teas/green.txt").write_text("stale", "utf-8")
    live.stamps = live.look()
    assert live.print_of(["teas", ".git"]) == was
    (shop / "teas/black.txt").write_text("fresh", "utf-8")
    live.stamps = live.look()
    assert live.print_of(["teas", ".git"]) != was


def test_nothing_to_play_is_said(shop: Path) -> None:
    assert "No test here plays a scenario yet" in Live(shop, quiet).play([])


def test_what_goes_wrong_with_a_run_is_said(shop: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    live = Live(shop, quiet)
    file, record = shop / ".tellback/languages.toml", "python -m tellback.record . {tests}"
    plays, runs = "The tests could not be played: ", "python -c "
    ends = {
        f"{runs}pass": f"{plays}it ended with 0",
        f"{runs}'print(7);print()'": f"{plays}7",
        f"{runs}'import teapot'": "ModuleNotFoundError: No module named 'teapot'. Start Tellback",
        f"{record} -k two": "These tests didn't run: test_shop.py::test_too_many",
        f"{runs}'import time;time.sleep(60)'": f"{plays}it took too long",
    }
    now = record
    for command, says in ends.items():
        change(file, now, command)
        now = command
        if "sleep" in command:
            monkeypatch.setattr(module, "LONGEST_RUN", 0.3)
        assert live.play(live.known()).startswith(says)


def test_a_change_while_all_tests_run_is_said(shop: Path) -> None:
    test = 'def test_mess():\n    open("prices.json", "a").write(" ")\n'
    (shop / "test_mess.py").write_text(test, "utf-8")
    change(shop / ".tellback/languages.toml", '["test_shop.py"]', '["test_mess.py"]')
    said = Live(shop, quiet).measure_all()
    assert said == "prices.json changed while the tests ran. Measure again to be sure"


def test_a_long_run_says_how_far_it_is(shop: Path) -> None:
    many = "import pytest\n\n\n@pytest.mark.parametrize('n', range(20))\ndef test_n(n):\n    pass\n"
    (shop / "test_many.py").write_text(many, "utf-8")
    heard: list[str] = []
    live = Live(shop, lambda _, news: heard.append(str(news["says"])))
    assert len(live.reach(["test_many.py"])) == len(range(20))
    assert heard == ["Ran 20 of about 1 tests"]
    assert live.measure.all == {}  # nothing of it is kept


def test_a_slow_test_says_in_which_part_it_is(shop: Path) -> None:
    heard: list[Data] = []
    change(shop / "shop.py", "import json\n", "import json\nimport time\n")
    change(
        shop / "shop.py", "    if cups > MAX_CUPS:", "    time.sleep(0.1)\n    if cups > MAX_CUPS:"
    )
    live = Live(shop, lambda _, news: heard.append(news))
    assert live.play([TWO]) == ""
    [where] = [x for x in heard if "station" in x]
    assert where["station"] == "."
    assert where["says"].startswith("Two cups: ")


def test_only_the_places_where_a_test_comes_by_are_broken(shop: Path) -> None:
    live = Live(shop, quiet)
    runs = live.reach(["test_shop.py"])
    (check, *_), *_ = module.Health(live.story.parts).places(runs).values()
    never: Data = {**check, "tests": []}
    live.probe([check, never])
    assert check["fault"]["by"] == "test_shop.py::test_too_many"
    assert not never.get("fault")


# ---- what happens after a file changed


def test_a_file_that_can_not_be_read_yet_waits(shop: Path) -> None:
    live = played(shop)
    live.allowed = True
    text = (shop / "shop.py").read_text("utf-8")
    (shop / "shop.py").write_text("def (", "utf-8")
    assert "shop.py changed, but it can't be read yet" in str(live.again())
    assert live.again() is None
    (shop / "shop.py").write_text(text, "utf-8")
    assert live.again() == "shop.py changed."
    assert live.again() == "shop.py changed. No recorded run uses it."
    assert live.again() is None


def test_the_tests_run_again_and_say_what_goes_another_way(shop: Path) -> None:
    live = played(shop)
    change(shop / "prices.json", "2", "3")
    assert live.again() == "prices.json changed."
    assert live.again() == "prices.json changed. Run the tests again to see what it does."
    live.allowed = True
    change(shop / "prices.json", "3", "2.0")
    live.again()
    assert live.again() == (
        "prices.json changed. Ran 1 test again: “Two cups” goes another way now."
    )
    change(shop / "shop.py", "    SOLD.append(tea)", "    SOLD.append(tea + 0)")
    live.again()
    assert live.again() == "shop.py changed. Ran 2 tests again: all go the same way as before."
    change(shop / ".tellback/languages.toml", " {tests}", " {tests} --nonsense")
    live.again()
    live.allowed = True
    change(shop / "prices.json", "2.0", "2")
    live.again()
    assert "The tests could not be played" in str(live.again())


def test_code_that_somebody_checked_out_waits_for_a_new_yes(shop: Path) -> None:
    live = played(shop)
    live.allowed = True
    git(shop, "checkout", "-q", "-b", "other")
    assert live.again() is None
    assert not live.allowed


def test_the_last_runs_are_there_the_next_time(shop: Path) -> None:
    live = played(shop)
    assert [r["result"] for r in routes(Live(shop, quiet))] == ["passed", "passed"]
    assert list(json.loads(live.kept.read_text("utf-8"))) == list(live.runs)
    assert live.kept.stat().st_mode & 0o077 == 0  # for nobody else on this computer

"""How well each part of a project is thought through, by its code, its document and its tests."""

import json
from pathlib import Path

import pytest

from tellback.data import Data
from tellback.health import Health
from tellback.live import Live
from tellback.test_support import change, quiet

SPEC = """
# Till

Keeps the money.

## Rules
| Rule | Says |
|---|---|
| TILL-1 | It is never too full |

## When things go wrong
| If | Then |
|---|---|
| The coin is not valid | It is given back |

- Two writers wait for each other at once

## Testing
- wrong form
"""
TILL = '''
"""Counts coins."""


class Till:
    """Where the money is."""

    def put(self, coin):
        """Take a coin."""
        if coin is None:
            raise ValueError("no coin")
        self.known.remove(coin)


class FakeTill:
    """A till that keeps nothing."""

    def put(self, coin):
        """Take nothing."""
        return coin


def pay(till, coin):
    """Pay with one coin."""
    return till.put(coin=coin)


def _count():
    """Count what is there."""
    return 0
'''
TESTS = '''
import pytest

from shop import count
from till.coins import FakeTill, Till, pay


@pytest.fixture
def stub():
    return FakeTill()


def test_till1_no_coin():
    """Somebody pays with nothing."""
    with pytest.raises(ValueError):
        pay(Till(), None)


def test_pay(stub):
    assert pay(stub, 1) == 1


def test_from_far():
    """It comes through another part."""
    assert count() == 0


def test_named():
    """It never comes near the till."""


def test_till1_words():
    """It only names the rule."""
'''


@pytest.fixture
def till(shop: Path) -> Path:
    """The shop with a till, which has a document of its own."""
    (shop / "till").mkdir()
    (shop / "till/SPEC.md").write_text(SPEC.lstrip(), "utf-8")
    (shop / "till/coins.py").write_text(TILL.lstrip(), "utf-8")
    count = "\n\ndef count():\n    from till.coins import _count\n\n    return _count()\n"
    with (shop / "shop.py").open("a", encoding="utf-8") as file:
        file.write(count)
    (shop / "test_till.py").write_text(TESTS.lstrip(), "utf-8")
    change(shop / ".tellback/languages.toml", '"test_shop.py"]', '"test_shop.py", "test_till.py"]')
    (shop / ".tellback/levels.toml").write_text(
        '[money]\nname = "Money"\nmeans = "x"\nfiles = "nothing.py|test_till.py*"\n', "utf-8"
    )
    return shop


def health(root: Path) -> tuple[Data, Data]:
    """What is known about the till after all tests ran, and about its questions."""
    live = Live(root, quiet)
    assert live.measure_all() == ""
    told = live.news()["health"]
    return told, {a["id"]: a for a in told["parts"]["till"]["asks"]}


def test_a_part_is_asked_what_its_own_code_makes_it_answer_for(till: Path) -> None:
    told, asks = health(till)
    assert asks["wrong"]["state"] == "tested"
    assert [p["says"] for p in asks["wrong"]["promises"]] == [
        "The coin is not valid: It is given back"
    ]
    assert asks["full"]["state"] == "tested"  # by the tests that name the rule
    assert told["parts"]["till"]["does"] == []


def test_a_promise_without_a_test_is_only_a_promise(till: Path) -> None:
    change(till / "test_till.py", "till1_", "")
    assert health(till)[1]["full"]["state"] == "promised"


def test_code_that_is_not_python_is_not_judged(till: Path) -> None:
    (till / "till/sound.js").write_text("beep()\n", "utf-8")
    change(till / "till/SPEC.md", "| TILL-1 | It is never too full |\n", "")
    assert health(till)[1]["full"]["state"] == "unknown"


def test_tel3_each_test_says_how_close_it_comes_and_what_it_pretends(till: Path) -> None:
    told, _ = health(till)
    tests = [t["id"].split("::")[1] for t in told["tests"]]
    close = {tests[n]: how for n, how in told["parts"]["till"]["tests"]}
    assert close == {
        "test_till1_no_coin": "asked",
        "test_pay": "asked",
        "test_from_far": "ran",
        "test_till1_words": "named",
    }
    fakes = {t["id"].split("::")[1]: t["fakes"] for t in told["tests"]}
    assert fakes["test_pay"] == ["FakeTill", "stub"]
    assert fakes["test_till1_no_coin"] == []
    levels = {t["id"].split("::")[1]: t["level"] for t in told["tests"]}
    assert (levels["test_pay"], levels["test_two"]) == ("money", "")


def test_an_error_that_a_part_hands_on_is_a_place_of_its_own(till: Path) -> None:
    change(till / "till/coins.py", 'raise ValueError("no coin")', 'raise OSError("no till")')
    change(till / "test_till.py", "ValueError", "OSError")
    more = '\n\n[ask.fails]\nto = ["counts"]\n[does.counts]\nmeans = "x"\nnames = ["put"]\n'
    (till / ".tellback/questions.toml").write_text(more, "utf-8")
    base = (Path(__file__).with_name("questions.toml")).read_text("utf-8")
    fails = base[base.index("[ask.fails]") : base.index("[ask.late]")]
    text = fails.replace('to = ["waits"]', 'to = ["counts"]')
    (till / ".tellback/questions.toml").write_text(
        f'{text}\n[does.counts]\nmeans = "x"\nnames = ["put"]\n', "utf-8"
    )
    told, asks = health(till)
    assert asks["fails"]["state"] == "tested"
    says = [p["says"] for p in told["parts"]["till"]["places"].values()]
    assert "hands OSError on to whoever asked" in says


def test_an_area_can_be_left_out(till: Path) -> None:
    (till / ".tellback/areas.toml").write_text(
        '[money]\nname = "Money"\nhealth = false\nfolders = ["till"]\n'
        '[shop]\nname = "Shop"\nfolders = ["."]\n',
        "utf-8",
    )
    live = Live(till, quiet)
    live.measure_all()
    assert list(live.news()["health"]["parts"]) == ["."]


def test_a_test_that_is_not_in_the_project_any_more_counts_for_nothing(till: Path) -> None:
    live = Live(till, quiet)
    live.measure_all()
    kept = live.measure.all
    gone = {**kept["runs"][0], "test": "test_shop.py::test_gone"}
    told = Health(live.story.parts).tell({**kept, "runs": [*kept["runs"], gone]})
    assert len(told["tests"]) == len(kept["runs"])


def test_what_was_broken_is_kept_in_between(till: Path) -> None:
    live = Live(till, quiet)
    live.measure_all()
    live.break_all([".", "till"])
    kept = json.loads(live.measure.kept.read_text("utf-8"))["faults"]
    assert len(kept) > 1
    assert kept == json.loads(json.dumps(live.measure.all["faults"]))

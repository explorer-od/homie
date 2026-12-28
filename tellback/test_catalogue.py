"""A test that checks nothing is pointed out, and one that checks through a helper is not."""

from pathlib import Path

from tellback.catalogue import catalogue
from tellback.data import Data
from tellback.reader import Reader

HELP = '''"""Helpers."""
import pytest

def must_sell(cups):
    deeper(cups)

def deeper(cups):
    assert cups

def round_and_round():
    round_and_round()

class Till:
    def counts(self):
        assert self

@pytest.fixture
def paid():
    yield 1
    assert True is not False
'''
TESTS = '''"""Tests."""
import pytest
from test_help import Till, must_sell as sold, paid, round_and_round

def test_shop1_direct():
    assert sold
    with pytest.raises(ValueError):
        raise ValueError

def test_through_a_helper():
    sold(1)

def test_through_a_method():
    Till().counts()

def test_through_a_fixture(paid):
    print(paid)

def test_nothing():
    print("fine")

def test_goes_round():
    round_and_round()

def test_always_true():
    assert True

def test_same():
    assert True
    print("fine")

def test_same_again():
    assert True
    print("fine")

def test_mock_is_asked(mock):
    mock.assert_called_once()
'''


def told(shop: Path) -> Data:
    (shop / "SPEC.md").write_text(
        "| Rule | What |\n|---|---|\n| SHOP-1 | Sells |\n| SHOP-2 | Counts |\n", "utf-8"
    )
    (shop / "test_help.py").write_text(HELP, "utf-8")
    (shop / "test_more.py").write_text(TESTS, "utf-8")
    reader = Reader(shop)
    rules = reader.rules()
    return catalogue(reader, rules, reader.tests(rules))


def rows(shop: Path) -> dict[str, Data]:
    return {t["id"].split("::")[1]: t for t in told(shop)["tests"] if "more" in t["id"]}


def test_tel1_the_checks_of_a_test_are_counted_also_in_what_it_calls(shop: Path) -> None:
    got = {name: (t["checks"], t["helped"]) for name, t in rows(shop).items()}
    assert got["test_shop1_direct"] == (2, 0)
    assert got["test_through_a_helper"] == (0, 1)
    assert got["test_through_a_method"] == (0, 1)
    assert got["test_through_a_fixture"] == (0, 1)
    assert got["test_mock_is_asked"] == (1, 0)


def test_tel1_a_test_that_can_not_fail_a_check_is_pointed_out(shop: Path) -> None:
    got = {name: t["weak"] for name, t in rows(shop).items() if t["weak"]}
    assert got == {
        "test_nothing": "No check was found: it only shows that nothing crashes",
        "test_goes_round": "No check was found: it only shows that nothing crashes",
        "test_always_true": "Its only check is always true",
        "test_same": "Its only check is always true",
        "test_same_again": "Its only check is always true",
    }
    assert rows(shop)["test_same_again"]["same"] == "test_more.py::test_same"


def test_tel1_a_rule_that_no_test_is_named_after_is_listed(shop: Path) -> None:
    got = told(shop)
    assert [(r["id"], r["tests"]) for r in got["rules"]] == [("SHOP-1", 1), ("SHOP-2", 0)]
    assert rows(shop)["test_shop1_direct"]["rule"] == "SHOP-1"
    assert rows(shop)["test_nothing"]["rule"] is None

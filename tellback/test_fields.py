"""The six fields of a change: what is read, and what a program refuses."""

from pathlib import Path

import pytest

from tellback.fields import Fields, read
from tellback.reader import Reader

GOOD = """
# Tea can be cold

> Please sell cold tea too

## Want
- Only hot tea is sold. Now cold tea is too `you: "sell cold tea"`

## Examples
| Kind | Given | When | Then | Test |
|---|---|---|---|---|
| works | tea | somebody asks | it is sold | `test_two` `you: "cold tea"` |
| refused | none | somebody asks | they hear no | `test_two` `assumed` |
| breaks | a leak | somebody asks | they hear why | `test_two` `rule: TEA-1` |

## Failure
Nothing is sold `code: shop.py`

## Touches
- The shop `code: shop.py#sell`

## Must not change
- The price `rule: tea1`

## Proof
- `test_shop.py::test_two`
"""


@pytest.fixture
def fields(shop: Path) -> Fields:
    reader = Reader(shop)
    return Fields(reader, {"TEA-1"}, reader.tests([]))


def test_a_change_with_every_field_and_source_is_accepted(fields: Fields) -> None:
    told = read(GOOD)
    assert (told["title"], told["request"]) == ("Tea can be cold", "Please sell cold tea too")
    assert [x["kind"] for x in told["examples"]] == ["works", "refused", "breaks"]
    assert fields.wrong("change.md", told) == []
    assert fields.ids(told["fields"]["Proof"][0]["tests"]) == ["test_shop.py::test_two"]


def test_each_empty_field_is_named_with_its_question(fields: Fields) -> None:
    wrong = fields.wrong("change.md", read(""))
    assert len(wrong) == 2 + 6 + 3
    assert wrong[0] == "change.md: it has no title. Begin with “# What changes”"
    assert "“Failure” is empty. What does a person see" in "".join(wrong)
    assert "no example “breaks”" in wrong[-1]


@pytest.mark.parametrize(
    ("was", "now", "says"),
    [
        ('`you: "sell cold tea"`', '`you: "give tea away"`', "isn't in the request"),
        ("`rule: tea1`", "`rule: TEA-9`", "there is no rule TEA-9"),
        ("`code: shop.py#sell`", "`code: kiosk.py`", "there is no file kiosk.py"),
        (" `code: shop.py`", "", "it doesn't say where this comes from"),
        ("they hear no | `test_two`", "they hear no |", "this example names no test"),
        ("::test_two", "::test_three", "there is no test “test_shop.py::test_three”"),
    ],
)
def test_a_line_that_does_not_hold_is_refused(
    fields: Fields, was: str, now: str, says: str
) -> None:
    assert was in GOOD
    wrong = fields.wrong("change.md", read(GOOD.replace(was, now)))
    assert len(wrong) == 1
    assert says in wrong[0]


def test_nothing_is_an_answer_for_the_examples(fields: Fields) -> None:
    rows = GOOD.index("| Kind"), GOOD.index("## Failure")
    told = read(f"{GOOD[: rows[0]]}- Nothing, only the words change `assumed`\n{GOOD[rows[1] :]}")
    assert fields.wrong("change.md", told) == []

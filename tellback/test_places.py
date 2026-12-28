"""The places in the code that deal with a question."""

import ast

import pytest

from tellback.faults import broken
from tellback.places import passed, places


def test_of_two_things_that_begin_at_the_same_letter_only_the_right_one_breaks() -> None:
    code = "def sell(cup, shop):\n    return cup.fits and shop.ask(cup).pour(cup)"
    asks = {"full": {"words": ["fits"]}, "late": {"calls": ["ask", "pour"]}}
    found = {p["says"]: broken(code, p, {})[0] for p in places(ast.parse(code), asks)}
    begins = "def sell(cup, shop):\n    return "
    assert found == {
        "needs that the cup's fits is set": f"{begins}True and shop.ask(cup).pour(cup)",
        "asks shop.ask": f"{begins}cup.fits and None.pour(cup)",
        "asks shop.ask(cup).pour": f"{begins}cup.fits and None",
    }


HANDS_ON = """
class Till:
    def pay(self):
        def count():
            pass

    def __init__(self):
        pass

    def _open(self):
        pass
"""
FAILS = {"fails": {"errors": [".*Error"], "passes": True}, "late": {"errors": ["Late.*"]}}


@pytest.mark.parametrize(
    ("fn", "error", "first"),
    [
        ("Till.pay", "OSError", 4),
        ("Till.pay.count", "OSError", 5),
        ("Till.__init__", "OSError", 8),
        ("Till._open", "OSError", None),  # nobody outside asks for it
        ("Till.gone", "OSError", None),
        ("Till.pay", "LateWarning", None),  # no question is about it
    ],
)
def test_a_function_that_hands_an_error_on_is_a_place(
    fn: str, error: str, first: int | None
) -> None:
    found = passed(ast.parse(HANDS_ON), fn, error, FAILS)
    assert (found and found["first"]) == first
    if found:
        assert (found["asks"], found["says"]) == (["fails"], "hands OSError on to whoever asked")

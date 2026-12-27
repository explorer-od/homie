"""The places in the code that deal with a question."""

import ast

from tellback.faults import broken
from tellback.places import places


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

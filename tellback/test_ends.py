"""How a walkthrough ended is said as it was: passed with nothing to show, skipped, or failed."""

import re
from collections.abc import Callable
from pathlib import Path

import pytest

from tellback.__main__ import counted
from tellback.compare import ORDER
from tellback.data import Data
from tellback.test_compare import walk
from tellback.test_review import commit, heard
from tellback.test_story import problems
from tellback.test_support import change

SKIP = '    if cups == 2:\n        pytest.skip("needs device")\n    if cups > MAX_CUPS:'
LIMIT = "    if cups > MAX_CUPS:"


def levels(told: Data) -> dict[str, str]:
    return {x["says"]: x["level"] for x in told["attention"]}


def add(shop: Path, test: str) -> None:
    """Put one more test at the end of the shop's own."""
    with (shop / "test_shop.py").open("a", encoding="utf-8") as file:
        file.write(f"\n\n{test}\n")


def test_tel1_a_test_that_runs_none_of_the_code_is_shown_with_its_result(shop: Path) -> None:
    commit(shop, "A shop")
    add(shop, "def test_math():\n    assert 1 + 1 == 2")
    told, _ = heard(shop)
    math = walk(told, "math")
    assert math["status"] == "unseen"
    assert (math["was"]["result"], math["now"]["result"]) == ("passed", "passed")
    says = "“math” (Somebody buys tea) passed on both, and ran none of the project's code"
    assert levels(told)[says] == "know"
    assert walk(told, "Two cups")["status"] == "same"


def test_a_test_that_passed_is_not_said_to_have_ended_before_it_began(shop: Path) -> None:
    add(shop, "def test_math():\n    assert 1 + 1 == 2")
    assert problems(shop) == ["test_shop.py::test_math: passed, and ran none of the project's code"]


def test_tel1_a_test_that_runs_none_of_the_code_can_still_fail(shop: Path) -> None:
    add(
        shop,
        'def test_price():\n    """The price."""\n    assert "2" in open("prices.json").read()',
    )
    commit(shop, "A shop")
    change(shop / "prices.json", "2", "3")
    price = walk(heard(shop, quick=True)[0], "The price")
    assert price["status"] == "fails"
    assert price["now"]["result"] == "failed"


def test_tel1_a_test_that_can_not_begin_any_more_fails_and_is_not_gone(shop: Path) -> None:
    fixture = "import pytest\n\n\n@pytest.fixture\ndef tea():\n"
    fixture += '    assert "2" in open("prices.json").read()\n'
    (shop / "conftest.py").write_text(fixture, "utf-8")
    change(shop / "test_shop.py", "def test_two():", "def test_two(tea):")
    commit(shop, "A shop")
    change(shop / "prices.json", "2", "3")
    told, _ = heard(shop, quick=True)
    assert walk(told, "Two cups")["status"] == "fails"
    assert levels(told)["“Two cups” (Somebody buys tea) passed before and fails now"] == "stop"


def test_tel1_a_test_that_is_skipped_now_does_not_fail_and_says_why(shop: Path) -> None:
    commit(shop, "A shop")
    change(shop / "shop.py", "import json\n", "import json\nimport pytest\n")
    change(shop / "shop.py", LIMIT, SKIP)
    told, _ = heard(shop)
    two = walk(told, "Two cups")
    assert two["status"] == "skipped"
    assert (two["now"]["result"], two["now"]["why"]) == ("skipped", "needs device")
    says = "“Two cups” (Somebody buys tea) passed before and is skipped now"
    assert levels(told)[says] == "check"
    assert next(x["why"] for x in told["attention"] if x["says"] == says) == "needs device"
    assert "stop" not in levels(told).values()
    assert not any("fails now" in x["says"] for x in told["look"])


def test_tel1_a_test_that_was_skipped_and_fails_now_did_not_fail_before(shop: Path) -> None:
    change(shop / "shop.py", "import json\n", "import json\nimport pytest\n")
    change(shop / "shop.py", LIMIT, SKIP)
    commit(shop, "A shop")
    change(shop / "shop.py", 'pytest.skip("needs device")', 'raise OSError("no device")')
    told, _ = heard(shop, quick=True)
    assert walk(told, "Two cups")["status"] == "fails"
    assert levels(told)["“Two cups” (Somebody buys tea) was skipped before and fails now"] == "stop"


@pytest.fixture
def ends(shop: Path, monkeypatch: pytest.MonkeyPatch) -> Callable[[str], list[Data]]:
    """A test that looks at something outside the code. It gives how "test_two" ended, twice."""
    look = f"os.getenv('SHOP_PROFILE') == 'local' and Path({str(shop.parent / 'lamp')!r}).exists()"
    change(
        shop / "test_shop.py",
        "from shop import",
        "import os\nfrom pathlib import Path\nfrom shop import",
    )
    change(shop / "test_shop.py", "sold() == [2]", f"sold() == [2]\n    assert {look}")
    commit(shop, "A shop")
    (shop.parent / "lamp").touch()

    def given(profile: str) -> list[Data]:
        monkeypatch.setenv("SHOP_PROFILE", profile)
        proof = heard(shop)[0]["evidence"]
        return [
            next(c["status"] for c in proof[side]["cases"] if c["id"].endswith("test_two"))
            for side in ("base", "head")
        ]

    return given


def test_tel1_another_environment_runs_the_old_tests_again(
    ends: Callable[[str], list[Data]],
) -> None:
    assert ends("local") == ["passed", "passed"]
    assert ends("remote") == ["failed", "failed"]


def test_tel1_a_kept_result_never_makes_the_same_code_look_worse(
    shop: Path, ends: Callable[[str], list[Data]]
) -> None:
    assert ends("local") == ["passed", "passed"]
    (shop.parent / "lamp").unlink()
    assert ends("local") == ["failed", "failed"]


def test_every_way_a_walkthrough_can_end_has_words_everywhere() -> None:
    assert {"skipped", "unseen"} <= set(ORDER)
    assert len(counted([{"status": x} for x in ORDER]).split(", ")) == len(ORDER)
    here = Path(__file__).parent
    page = (here / "review.js").read_text("utf-8").split("const WALK = {")[1].split("\n};")[0]
    assert set(re.findall(r"^  (\w+): \[", page, re.MULTILINE)) == set(ORDER)
    style = (here / "review.css").read_text("utf-8")
    assert [x for x in ORDER if f".sq.{x}" not in style] == ["same"]


def test_a_walkthrough_that_needs_somebody_to_type_is_not_compared(shop: Path) -> None:
    change(shop / ".tellback/types.toml", "[kinds.works]", "[kinds.works]\ntyped = true")
    commit(shop, "A shop")
    change(shop / "prices.json", "2", "3")
    two = walk(heard(shop, quick=True)[0], "Two cups")
    assert two["status"] == "notrun"
    assert (two["was"]["result"], two["now"]["result"]) == ("not run", "not run")

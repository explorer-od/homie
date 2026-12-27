"""What the page tells about a scenario, and what is wrong with a test or its labels."""

from pathlib import Path

from tellback.live import Live
from tellback.test_support import change, played, quiet, routes


def test_a_test_that_could_not_begin_has_nothing_to_show(shop: Path) -> None:
    fails = "import pytest\n\n\n@pytest.fixture\ndef tea():\n    raise OSError('no tea')\n"
    (shop / "conftest.py").write_text(fails, "utf-8")
    change(shop / "test_shop.py", "def test_two():", "def test_two(tea):")
    live = played(shop)
    assert routes(live)[1]["steps"] == []
    why = "test_shop.py::test_two: failed before it began. OSError: no tea"
    assert why in live.news()["problems"]


def test_code_that_is_not_python_is_listed_as_code_that_no_scenario_reaches(shop: Path) -> None:
    (shop / "sound.js").write_text("beep()\n", "utf-8")
    assert Live(shop, quiet).news()["unseen"] == ["shop.py", "sound.js"]

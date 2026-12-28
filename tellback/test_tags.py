"""What the search for tags says when it can't be complete, and when it is."""

from pathlib import Path

import pytest

from tellback import tags
from tellback.test_support import Play

HIDES = """

def hides(does):
    def inside(self):
        does(self)
    return inside

class Lent:
    @hides
    def test_lent(self):
        pass

class TestTakes(Lent):
    pass
"""


def test_a_lent_test_is_known_when_its_decorator_hides_it(
    shop: Path, play: Play, capsys: pytest.CaptureFixture[str]
) -> None:
    with (shop / "test_shop.py").open("a", encoding="utf-8") as file:
        file.write(HIDES)
    play(tags, "test_shop.py")
    out = capsys.readouterr().out
    assert "test_shop.py::TestTakes::test_lent" in out
    assert "Incomplete collection" not in out

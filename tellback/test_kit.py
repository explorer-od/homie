"""A toolkit changes how a project is drawn, in small files, and never what is said."""

from pathlib import Path

import pytest

from tellback.data import Data
from tellback.kit import KITS, kits, marks, using
from tellback.layout import layout
from tellback.live import Live
from tellback.look import look
from tellback.overview import overview
from tellback.page import HERE, icons, page
from tellback.truth import body

SHIPPED = {"contrast", "night", "paper", "workshop"}

OWN = """
says = "Green, for a tea shop"
[look.colours.light]
main = "#0b6b3a"
[look.shape]
round = 2
[page.names]
home = "The shop"
[icons]
cup = "M5 8h11v6a4 4 0 0 1-4 4H9a4 4 0 0 1-4-4z"
[[mark]]
paths = ["*"]
icon = "cup"
tone = 3
"""


def write(shop: Path, name: str, text: str) -> None:
    (shop / ".tellback" / name).write_text(text, "utf-8")


@pytest.fixture
def green(shop: Path) -> Path:
    write(shop, "green.kit.toml", OWN)
    write(shop, "kit.toml", 'use = "green"\n')
    return shop


def seen(shop: Path) -> Data:
    return overview(Live(shop, lambda _kind, _news: None))


def test_a_project_without_a_toolkit_keeps_the_usual_look(shop: Path) -> None:
    kit, bad = using(shop)
    assert (kit, bad) == ({"name": ""}, [])
    assert not look(shop / ".tellback/look.toml", kit)[1]


def test_a_toolkit_gives_colours_drawings_marks_and_names(green: Path) -> None:
    kit, bad = using(green)
    assert not bad
    whole, wrong = look(green / ".tellback/look.toml", kit)
    assert not wrong
    assert (whole["colours"]["light"]["main"], whole["shape"]["round"]) == ("#0b6b3a", 2)
    assert "cup" in icons(green, kit)
    told = seen(green)
    assert told["problems"] == []
    assert told["layout"]["names"]["home"] == "The shop"
    assert {"icon": "cup", "tone": 3} in told["marks"].values()


def test_the_projects_own_line_wins_over_its_toolkit(green: Path) -> None:
    write(green, "look.toml", "shape.round = 9\n")
    write(green, "page.toml", 'names.home = "Tea"\n')
    write(green, "icons.toml", 'cup = "M1 1h2"\n')
    write(green, "marks.toml", '[[mark]]\npaths = ["*"]\nicon = "cup"\ntone = 6\n')
    kit, _ = using(green)
    whole, _ = look(green / ".tellback/look.toml", kit)
    assert (whole["shape"]["round"], whole["colours"]["light"]["main"]) == (9, "#0b6b3a")
    assert layout(green)[0]["names"]["home"] == "Tea"
    assert icons(green, kit)["cup"] == "M1 1h2"
    assert {"icon": "cup", "tone": 6} in seen(green)["marks"].values()


@pytest.mark.parametrize("name", sorted(SHIPPED))
def test_every_toolkit_that_comes_with_tellback_can_be_read_and_used(shop: Path, name: str) -> None:
    write(shop, "kit.toml", f'use = "{name}"\n')
    kit, bad = using(shop)
    assert kit["says"]
    text, wrong = page(shop, seen(shop))
    assert [*bad, *wrong, *body(text)["problems"]] == []
    drawn = icons(shop, kit)
    assert [m["icon"] for m in kit.get("mark", []) if m["icon"] not in drawn] == []


@pytest.mark.parametrize(
    ("file", "text", "says"),
    [
        pytest.param("kit.toml", 'use = "gold"', "there is no toolkit gold", id="unknown"),
        pytest.param("kit.toml", "use = 5", "use must be the name of a toolkit", id="a_number"),
        pytest.param("kit.toml", "= =", "kit.toml can't be read", id="a_broken_choice"),
        pytest.param("green.kit.toml", "= =", "green.kit.toml can't be read", id="a_broken_kit"),
        pytest.param("green.kit.toml", "sound = 1", "there is no setting sound", id="unknown_part"),
        pytest.param("green.kit.toml", "look = 1", "look must be a table", id="no_table"),
        pytest.param(
            "green.kit.toml",
            "look.shape.round = 99",
            "green.kit.toml: shape.round is 99",
            id="a_wrong_look",
        ),
        pytest.param(
            "green.kit.toml",
            'page.home = ["parts"]',
            "green.kit.toml: home agree, stands can't be left out",
            id="a_warning_left_out",
        ),
        pytest.param("green.kit.toml", "icons.cup = 5", "icons.cup must be lines", id="no_lines"),
        pytest.param(
            "icons.toml", 'cup = "<b>"', "icons.toml: cup must be lines", id="no_lines_of_its_own"
        ),
        pytest.param("icons.toml", "= =", "icons.toml can't be read", id="broken_icons"),
        pytest.param("marks.toml", "= =", "marks.toml can't be read", id="broken_marks"),
        pytest.param("marks.toml", "mark = 5", "mark must be a list", id="marks_are_no_list"),
        pytest.param(
            "marks.toml",
            '[[mark]]\npaths = ["*"]\nicon = "sun"',
            "there is no drawing sun",
            id="an_unknown_drawing",
        ),
        pytest.param(
            "marks.toml", '[[mark]]\npaths = ["*"]\ntone = 9', "tone 9", id="an_unknown_tone"
        ),
        pytest.param(
            "marks.toml",
            '[[mark]]\npaths = ["moon"]\ntone = 1',
            "moon fits no area and no part",
            id="a_path_that_fits_nothing",
        ),
        pytest.param("marks.toml", "[[mark]]\ntone = 1", "needs paths", id="no_paths"),
    ],
)
def test_tel1_a_wrong_line_in_a_toolkit_is_named(
    green: Path, file: str, text: str, says: str
) -> None:
    write(green, file, text)
    told = seen(green)
    _, bad = page(green, told)
    assert says in "\n".join([*told["problems"], *bad])


def test_the_page_can_show_every_toolkit(green: Path) -> None:
    given = {k["name"]: k for k in kits(green)}
    assert set(KITS) < set(given)
    assert given["green"]["css"].count("--main: #0b6b3a") == 1
    assert [k["name"] for k in given.values() if k["used"]] == ["green"]
    assert seen(green)["kits"] == kits(green)


def test_the_first_rule_that_fits_marks_a_part() -> None:
    rules = [{"paths": ["a/*"], "icon": "key"}, {"paths": ["*"], "icon": "part", "tone": 2}]
    names = {"key", "part"}
    given, bad = marks([("marks.toml", rules)], ["a/b", "c"], names)
    assert (given, bad) == ({"a/b": {"icon": "key"}, "c": {"icon": "part", "tone": 2}}, [])


def test_the_kits_stand_beside_the_page() -> None:
    assert {f.name.removesuffix(".kit.toml") for f in HERE.glob("*.kit.toml")} == SHIPPED
    assert set(KITS) == SHIPPED

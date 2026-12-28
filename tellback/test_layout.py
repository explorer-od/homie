"""A project can arrange its page, and can not leave a warning out."""

from pathlib import Path

import pytest

from tellback.layout import layout


def own(shop: Path, text: str) -> Path:
    (shop / ".tellback/page.toml").write_text(text, "utf-8")
    return shop


def test_without_a_file_of_its_own_a_project_has_the_usual_page(shop: Path) -> None:
    whole, bad = layout(shop)
    assert whole["home"][0] == "agree"
    assert whole["commands"]["test"] == "python -m pytest -x -q -p no:cacheprovider --tb=no {test}"
    assert not bad


def test_a_project_changes_the_order_the_names_and_the_commands(shop: Path) -> None:
    text = 'home = ["requests", "agree", "stands"]\n'
    text += '[names]\nplan = "Roadmap"\n[commands]\ntest = "go {test}"\n'
    whole, bad = layout(own(shop, text))
    assert whole["home"] == ["requests", "agree", "stands"]
    assert (whole["names"]["plan"], whole["names"]["tests"]) == ("Roadmap", "The tests")
    assert whole["commands"]["test"] == "go {test}"
    assert not bad


def test_a_project_chooses_what_the_picture_can_be_coloured_by(shop: Path) -> None:
    whole, bad = layout(own(shop, 'lenses = ["proven", "uses"]\n'))
    assert whole["lenses"] == ["proven", "uses"]
    assert not bad


def test_a_project_arranges_the_walkthrough_and_its_details(shop: Path) -> None:
    text = '[walk]\npictures = ["map"]\nsteps = "every"\nopen = 1\ndetails = ["code", "log"]\n'
    whole, bad = layout(own(shop, text))
    assert whole["walk"] == {
        "pictures": ["map"],
        "steps": "every",
        "open": 1,
        "details": ["code", "log"],
    }
    assert not bad


@pytest.mark.parametrize(
    ("text", "says"),
    [
        pytest.param('home = ["parts"]', "agree, stands can't be left out", id="warnings_left_out"),
        pytest.param('views = ["home"]', "health can't be left out", id="health_left_out"),
        pytest.param('home = ["agree", "stands", "ads"]', "there is no ads", id="an_unknown_part"),
        pytest.param('home = "agree"', "home must be a list", id="a_text_for_a_list"),
        pytest.param("home = [5]", "home must be a list of names", id="a_number_in_a_list"),
        pytest.param("[names]\nplan = 5", "names.plan must be text", id="a_number_for_a_name"),
        pytest.param("[names]\nads = 'x'", "there is no setting names.ads", id="an_unknown_name"),
        pytest.param("names = 5", "names must be a table", id="a_number_for_a_table"),
        pytest.param("ads = 5", "there is no setting ads", id="an_unknown_setting"),
        pytest.param("= =", "page.toml can't be read", id="a_file_that_is_broken"),
    ],
)
def test_tel1_a_wrong_line_is_named_and_hides_nothing(shop: Path, text: str, says: str) -> None:
    usual, _ = layout(shop)
    whole, bad = layout(own(shop, text))
    assert says in bad[0]
    assert whole == usual


@pytest.mark.parametrize(
    ("text", "says"),
    [
        pytest.param("walk.pictures = []", "walk.pictures needs at least one", id="no_picture"),
        pytest.param('walk.steps = "few"', "must be one of: main, every", id="unknown_steps"),
        pytest.param("walk.steps = 5", "must be one of: main, every", id="a_number_for_steps"),
        pytest.param("walk.open = 40", "must be a number from 0 to 20", id="too_many_open"),
        pytest.param("walk.open = true", "must be a number from 0 to 20", id="yes_for_a_number"),
        pytest.param('walk.details = ["code"]', "log can't be left out", id="the_log_left_out"),
    ],
)
def test_tel1_a_wrong_line_for_the_walkthrough_is_named(shop: Path, text: str, says: str) -> None:
    usual, _ = layout(shop)
    whole, bad = layout(own(shop, text))
    assert says in bad[0]
    assert whole == usual


@pytest.mark.parametrize(
    ("text", "says"),
    [
        pytest.param('lenses = ["uses"]', "proven can't be left out", id="proven_left_out"),
        pytest.param('lenses = ["proven", "x"]', "there is no x", id="an_unknown_lens"),
    ],
)
def test_tel1_a_wrong_lens_is_named_and_proven_stays(shop: Path, text: str, says: str) -> None:
    usual, _ = layout(shop)
    whole, bad = layout(own(shop, text))
    assert says in bad[0]
    assert whole == usual

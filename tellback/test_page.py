"""The scripts of a page fit together: a name that two of them use would leave the page empty."""

import re
import tomllib
from collections import Counter
from pathlib import Path

from tellback.data import Data
from tellback.live import Live
from tellback.look import css, look
from tellback.overview import overview
from tellback.page import HERE, page
from tellback.test_support import change


def quiet(kind: str, news: Data) -> None:
    """Nobody listens."""


def names(script: str) -> Counter[str]:
    """Every name that a script gives at its outermost level."""
    found: Counter[str] = Counter()
    for line in script.splitlines():
        if m := re.match(r"(?:async )?function (\w+)", line):
            found[m[1]] += 1
        elif m := re.match(r"(?:const|let) (.*)", line):
            found[re.split(r"\W", m[1])[0]] += 1
    return found


def test_no_two_scripts_of_the_page_use_the_same_name(shop: Path) -> None:
    text, bad = page(shop, overview(Live(shop, quiet)))
    assert not bad
    found = names(text[text.rindex("<script>") :])
    assert found["planPage"] == found["testsPage"] == found["home"] == 1
    assert [name for name, times in found.items() if times > 1] == []


def test_every_mark_in_the_page_was_replaced(shop: Path) -> None:
    text, _ = page(shop, overview(Live(shop, quiet)))
    assert re.findall(r"/\*[A-Z]+\*/", text) == []


def test_tel1_a_page_says_what_it_was_read_from_and_how_to_run_it_again(shop: Path) -> None:
    told = overview(Live(shop, quiet))
    assert told["source"]["changed"] is True
    assert told["catalogue"]["tests"][0]["id"].startswith("test_shop.py::")
    assert "{test}" in told["layout"]["commands"]["test"]


def test_a_wrong_setting_for_the_page_or_the_plan_is_a_problem_to_solve(shop: Path) -> None:
    (shop / ".tellback/page.toml").write_text("home = []\n", "utf-8")
    (shop / ".tellback/plans.toml").write_text("want = 5\n", "utf-8")
    problems = overview(Live(shop, quiet))["problems"]
    assert "page.toml: home agree, stands can't be left out" in problems
    assert "plans.toml: want must be text" in problems


def test_the_history_is_read_where_the_project_is(shop: Path, tmp_path: Path) -> None:
    change(shop / "prices.json", "2", "3")
    assert overview(Live(shop, quiet), tmp_path)["source"]["branch"] == ""


def told_by_the_page() -> str:
    """Everything that the page is made of, without the project's data."""
    files = [HERE / "page.html", *HERE.glob("*.css"), *HERE.glob("*.js")]
    return "\n".join(f.read_text("utf-8") for f in sorted(files))


def test_the_page_takes_its_colours_and_drawings_from_the_toolkit(tmp_path: Path) -> None:
    text = told_by_the_page()
    assert re.findall(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|[:\s](?:white|black)[;}]", text) == []
    whole, _ = look(tmp_path / "none.toml")
    given = set(re.findall(r"--([\w-]+):", css(whole) + text))
    assert set(re.findall(r"var\(--([\w-]+)", text)) - given == set()
    drawn = tomllib.loads((HERE / "icons.toml").read_text("utf-8"))
    named = set(re.findall(r"""\bicon\("([\w-]+)\"""", text))
    assert named
    assert named - set(drawn) == set()
    assert "homie" not in text.lower()

"""What the page tells about a scenario, and what is wrong with a test or its labels."""

import ast
from pathlib import Path

import pytest

from tellback import values
from tellback.data import limit, wrong
from tellback.live import Live
from tellback.programs import git
from tellback.proof import Proof
from tellback.source import Source
from tellback.test_support import change, played, quiet, routes
from tellback.truth import made_up

KINDS = ".tellback/types.toml"


def problems(root: Path) -> list[str]:
    """What is wrong after a run."""
    told: list[str] = played(root).news()["problems"]
    return told


def test_a_title_can_take_its_words_from_the_run(shop: Path) -> None:
    change(shop / "test_shop.py", "Somebody buys tea.", "Somebody buys {cups} cups, {milk}.")
    live = played(shop)
    told = live.news()
    assert told["scenarios"][0]["title"] == "Somebody buys 9 cups, …"
    assert "test_shop.py: {milk} isn't in what was recorded" in told["problems"]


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


def test_a_kind_that_a_scenario_needs_is_missed(shop: Path) -> None:
    refused = '[kinds.refused]\nstatus = ["refused"]\nmeans = "x"\nneeded = true\n[kinds.works]'
    change(shop / KINDS, "[kinds.works]", refused)
    change(shop / KINDS, 'status = ["done"]', 'needed = true\nstatus = ["done"]')
    assert problems(shop) == ["test_shop.py: no test plays a “refused” of this scenario"]


def test_a_label_that_is_no_kind_is_named(shop: Path) -> None:
    change(shop / "test_shop.py", "Kind: works", "Kind: wonders")
    [said] = problems(shop)
    assert said.endswith("there is no kind “wonders”. Choose from: works, breaks")


def test_a_label_that_the_run_does_not_show_is_named(shop: Path) -> None:
    change(shop / "test_shop.py", "Kind: works", "Kind: breaks")
    [said] = problems(shop)
    assert "it is labelled “breaks”, but the run ended with done" in said


def test_a_private_word_in_the_log_is_a_warning(shop: Path) -> None:
    change(shop / KINDS, "[saves]", '[logs]\nprivate = ["guest"]\n[saves]')
    change(shop / "shop.py", "def sell(cups):", "def sell(cups, guest='Ada'):")
    change(shop / "shop.py", "    keep(cups)\n", "    print(guest, 'pays')\n    keep(cups)\n")
    live = played(shop)
    assert "Two cups: a log line at step 1 holds a private value" in live.news()["warnings"]
    assert [x.get("private") for x in routes(live)[1]["log"]] == [True]


def test_what_was_so_before_a_test_is_told_from_its_fixtures(shop: Path) -> None:
    fixtures = '''import pytest

from shop import SOLD, sell, sold


@pytest.fixture
def clean():
    """Nothing was sold yet."""
    SOLD.clear()


@pytest.fixture
def warm():
    """The tea is warm."""

'''
    change(shop / "test_shop.py", "from shop import SOLD, sell, sold\n", fixtures)
    use = '@pytest.mark.usefixtures("warm")\n@pytest.mark.filterwarnings("ignore")\n'
    use += "def test_two(clean, tmp_path):"
    change(shop / "test_shop.py", "def test_two():", use)
    before = [x["says"] for x in routes(played(shop))[1]["proof"]["setup"]]
    assert before == ["Nothing was sold yet.", "The tea is warm."]


def test_a_test_in_a_class_is_a_scenario_too(shop: Path) -> None:
    text = (shop / "test_shop.py").read_text("utf-8")
    at = text.index("def test_two")
    inside = "".join(f"    {x}\n" if x else "\n" for x in text[at:].splitlines())
    inside = inside.replace("def test_two()", "def test_two(self)")
    (shop / "test_shop.py").write_text(f"{text[:at]}class TestTea:\n{inside}", "utf-8")
    live = Live(shop, quiet)
    assert live.known()


def test_what_a_person_wrote_at_a_check_is_shown_with_it(shop: Path) -> None:
    check = "    if cups > MAX_CUPS:\n"
    change(shop / "shop.py", check, f"    # The pot is small.\n    # It holds five.\n{check}")
    under = "    if cups < 0:\n        # Nobody can give tea back.\n        # Not here.\n"
    change(shop / "shop.py", "    if cups < 0:\n", under)
    [full, back] = routes(played(shop))[1]["steps"][0]["checks"]
    assert full["why"] == "The pot is small. It holds five."
    assert back["why"] == "Nobody can give tea back. Not here."


def test_who_asked_is_what_the_code_itself_found_out(shop: Path) -> None:
    change(shop / KINDS, "[saves]", '[stage]\nwho = "Guest"\n[says]\nGuest = "{name}"\n[saves]')
    guest = "@dataclass\nclass Guest:\n    name: str\n\n\ndef knows():\n    return Guest('Ada')\n"
    change(shop / "shop.py", "import json\n", "import json\nfrom dataclasses import dataclass\n")
    change(shop / "shop.py", "def keep(tea):", f"{guest}\n\ndef keep(tea):")
    change(shop / "shop.py", "    keep(cups)\n", "    knows()\n    keep(cups)\n")
    many, two = routes(played(shop))
    assert (many["who"], two["who"]) == ("", "Ada")


def test_labels_that_changed_since_the_last_commit_are_shown(shop: Path) -> None:
    git(shop, "add", "-A")
    git(shop, "-c", "user.name=a", "-c", "user.email=a@example.org", "commit", "-qm", "A shop")
    change(shop / "test_shop.py", "Somebody buys tea.", "Somebody buys cold tea.")
    assert Live(shop, quiet).story.reader.before("test_shop.py", {"title": "x"}) == {
        "title": "Somebody buys tea",
        "scenario": "tea",
    }
    (shop / "test_shop.py").write_text("def (", "utf-8")
    git(shop, "add", "-A")
    git(shop, "-c", "user.name=a", "-c", "user.email=a@example.org", "commit", "-qm", "Broken")
    change(shop / "test_shop.py", "def (", '"""Somebody buys tea."""')
    assert Live(shop, quiet).story.reader.before("test_shop.py", {}) == {}


@pytest.mark.parametrize(
    ("field", "value", "says"),
    [
        ({"type": "string"}, 5, "it is no string"),
        ({"type": "string"}, "tea", ""),
        ({"minimum": 2}, 1, "it is under 2"),
    ],
)
def test_a_value_is_held_against_its_format(
    field: dict[str, object], value: object, says: str
) -> None:
    assert says in wrong(field, value)


def test_a_list_of_words_is_said_as_words() -> None:
    assert values.say(["green", "black"]) == "green, black"
    assert (values.say(None), values.say(3)) == ("", "3")


def test_tel1_a_route_without_a_run_is_caught(shop: Path) -> None:
    live = played(shop)
    told = live.news()
    runs = dict(live.runs)
    del runs["test_shop.py::test_two"]
    told["scenarios"][0]["routes"][0]["steps"] = []
    assert made_up(told, runs, live.story.types) == [
        "test_shop.py::test_two: the page shows it, but no run of it is known"
    ]


def test_a_part_that_only_hands_the_question_on_is_no_step(shop: Path) -> None:
    """The till asks itself, then the shop. What the shop does is the step."""
    (shop / "till").mkdir()
    (shop / "till/__init__.py").write_text("", "utf-8")
    (shop / "till/desk.py").write_text(
        "from shop import sell\n\n\ndef take(cups):\n    return sell(cups)\n", "utf-8"
    )
    (shop / "bell").mkdir()
    (shop / "bell/__init__.py").write_text("", "utf-8")
    bell = "from till.desk import take\n\n\ndef ring(cups):\n    a = 1\n    b = 2\n    c = 3\n"
    bell += (
        "    d = 4\n    e = back(cups)\n    return e\n\n\ndef back(cups):\n    return take(cups)\n"
    )
    (shop / "bell/rings.py").write_text(bell, "utf-8")
    change(
        shop / "test_shop.py", "from shop import", "from bell.rings import ring\nfrom shop import"
    )
    change(shop / "test_shop.py", 'sell(2)["total"]', 'ring(2)["total"]')
    steps = [(x["station"], x["main"]) for x in routes(played(shop))[1]["steps"]]
    assert steps[0] == ("bell", True)
    assert (".", False) in steps


@pytest.mark.parametrize(
    ("field", "says"),
    [
        ({"const": 1}, "always 1"),
        ({"enum": ["a", 2]}, "one of a, 2"),
        ({"minLength": 1, "maxLength": 9}, "1 to 9 characters"),
        ({"maxItems": 3}, "at most 3 items"),
        ({"minimum": 0}, "at least 0"),
        ({"pattern": "^a"}, "written like ^a"),
    ],
)
def test_what_a_format_allows_is_said_in_words(field: dict[str, object], says: str) -> None:
    assert limit(field) == says


def test_a_comment_can_begin_the_file() -> None:
    text = ["# The pot is small.", "if full:", "    pass"]
    (check,) = ast.parse("\n".join(text)).body
    assert isinstance(check, ast.If)
    assert Source.comment(text, check) == "The pot is small."


def test_a_class_of_tests_has_no_fixtures_of_its_own(shop: Path) -> None:
    text = (shop / "test_shop.py").read_text("utf-8")
    (shop / "test_shop.py").write_text(f"{text}\n\nclass TestTea:\n    pass\n", "utf-8")
    story = Live(shop, quiet).story
    assert Proof(story.reader, story.source).setup("test_shop.py::TestTea") == []


def test_a_question_that_a_part_only_hands_to_itself_is_what_it_asked(shop: Path) -> None:
    way = Live(shop, quiet).story.way
    call = {"ran": [1], "fn": "serve", "file": "shop.py"}
    asked = {"station": "till", "calls": [{**call, "ran": [1, 2, 3, 4, 5]}], "inside": []}
    keeper = {"station": ".", "calls": [call], "inside": [asked]}
    assert list(way.through([keeper], keeper)) == [asked]
    assert list(way.through([asked], keeper)) == [asked]

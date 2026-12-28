"""What tests say about themselves, and which rules nobody claims to test."""

import runpy
import sys
from pathlib import Path

import pytest

from tellback import tags
from tellback.claimed import KINDS, claims
from tellback.test_support import Play, change, tellback

RULES = """
# shop

Sells tea.

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| TEA-1 | Nobody gets more than the pot holds. | Ask for too much |
| TEA-2 | What was sold is written down. | Look afterwards |
"""
MARKERS = """
[pytest]
markers =
    proves(rule, kind): what it tries to break
    still_works(rule): what goes on working
"""


@pytest.fixture
def ruled(shop: Path) -> Path:
    """The shop with two rules, a tagged test, and a list that says it was started."""
    (shop / "SPEC.md").write_text(RULES.lstrip(), "utf-8")
    (shop / "pytest.ini").write_text(MARKERS.lstrip(), "utf-8")
    (shop / ".tellback/started.toml").write_text('parts = ["."]\n', "utf-8")
    tagged = 'import pytest\n\n\n@pytest.mark.proves("TEA-1", kind="very much")\ndef test_too_many'
    change(shop / "test_shop.py", "def test_too_many", tagged)
    change(shop / ".tellback/languages.toml", "suite", "tags = "
           '"python -m tellback.tags . {tests}"\nsuite')  # fmt: skip
    return shop


def tag(shop: Path, says: str) -> None:
    """Put another tag on the second test."""
    change(shop / "test_shop.py", "def test_two", f"@pytest.mark.{says}\ndef test_two")


def test_pytest_tells_the_tags_and_runs_nothing(ruled: Path, play: Play) -> None:
    tag(ruled, 'still_works("TEA-1")\n@pytest.mark.skip')
    change(ruled / "test_shop.py", "assert sell(9)", "assert not sell(9)")
    first, second = [x["tag"] for x in play(tags, "test_shop.py")]
    test = "test_shop.py::test_too_many"
    assert first == {"test": test, "tag": "proves", "rule": "TEA-1", "kind": "very much"}
    assert second["test"] == "test_shop.py::test_two"
    assert (second["tag"], second["rule"], second["kind"]) == ("still_works", "TEA-1", "")


def test_pytest_tells_what_is_wrong_with_a_tag_that_says_two_things(
    ruled: Path, play: Play
) -> None:
    tag(ruled, 'proves("MISSING", rule="TEA-2", kind="again")')
    _, second = [x["tag"] for x in play(tags, "test_shop.py")]
    assert (second["rule"], second["kind"]) == ("", "")
    assert second["wrong"] == "multiple values for argument 'rule'"


def test_a_claim_answers_one_question_and_the_others_stay_open(ruled: Path) -> None:
    told, wrong = claims(ruled)
    assert not wrong
    assert told[0] == ".: 1 of 12 questions claimed, 11 not tested"
    assert "  TEA-1, very much: claimed by test_shop.py::test_too_many" in told
    assert "  TEA-2: not tested for at once, broken line, many steps, another's data, " in told[-1]


def test_a_test_with_many_cases_claims_once(ruled: Path) -> None:
    many = "@pytest.mark.parametrize('cups', [7, 8])\ndef test_too_many(cups"
    change(ruled / "test_shop.py", "def test_too_many(", many)
    told, _ = claims(ruled)
    assert "  TEA-1, very much: claimed by test_shop.py::test_too_many" in told


def test_a_counter_test_claims_nothing(ruled: Path) -> None:
    tag(ruled, 'still_works("TEA-2")')
    told, wrong = claims(ruled)
    assert not wrong
    assert told[0] == ".: 1 of 12 questions claimed, 11 not tested"


@pytest.mark.parametrize(
    ("says", "why"),
    [
        ('proves("TEA-9", kind="again")', "no SPEC.md has a rule TEA-9"),
        ('proves("TEA-2", kind="agian")', "there is no kind “agian”. The kinds are at once, "),
        ('proves("TEA-2")', "it has to say the kind too, as in proves("),
        ("proves()", "it has to name a rule"),
        ('still_works("TEA-9")', "no SPEC.md has a rule TEA-9"),
    ],
)
def test_a_tag_that_fits_nothing_is_wrong(ruled: Path, says: str, why: str) -> None:
    tag(ruled, says)
    _, (wrong,) = claims(ruled)
    assert wrong.startswith("test_shop.py::test_two: ")
    assert why in wrong


def test_a_part_that_nobody_started_is_counted_and_never_wrong(ruled: Path) -> None:
    (ruled / ".tellback/started.toml").unlink()
    told, wrong = claims(ruled)
    assert not wrong
    assert told == ["Not started: 1 part with 2 rules"]


def test_a_list_that_names_no_part_is_wrong(ruled: Path) -> None:
    (ruled / ".tellback/started.toml").write_text('parts = ["cellar"]\n', "utf-8")
    _, wrong = claims(ruled)
    assert wrong == [".tellback/started.toml: there is no part “cellar” with rules and code"]


def test_tests_that_can_not_be_read_are_never_taken_for_no_tags(ruled: Path) -> None:
    (ruled / "test_shop.py").write_text("import nothing_like_this\n", "utf-8")
    _, (wrong,) = claims(ruled)
    assert "The tags could not be read" in wrong
    assert "nothing_like_this" in wrong


def test_the_command_fails_only_for_what_is_wrong(ruled: Path) -> None:
    done = tellback("claims", at=ruled)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "1 of 12 questions claimed" in done.stdout
    tag(ruled, 'proves("TEA-9", kind="again")')
    done = tellback("claims", at=ruled)
    assert done.returncode == 1
    assert "no SPEC.md has a rule TEA-9" in done.stdout


def test_a_rule_with_a_claim_for_every_kind_has_nothing_left_to_name(ruled: Path) -> None:
    tag(ruled, "\n@pytest.mark.".join(f'proves("TEA-2", kind="{k}")' for k in KINDS))
    told, wrong = claims(ruled)
    assert not wrong
    assert told[0] == ".: 7 of 12 questions claimed, 5 not tested"
    assert not any(x.startswith("  TEA-2: not tested") for x in told)


def test_it_runs_as_a_program_too(
    ruled: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(ruled)
    monkeypatch.setattr(sys, "argv", ["tags", str(ruled), "test_shop.py"])
    known = set(sys.modules)
    monkeypatch.delitem(sys.modules, "tellback.tags")
    with pytest.raises(SystemExit) as end:
        runpy.run_module("tellback.tags", run_name="__main__")
    for name in set(sys.modules) - known:
        del sys.modules[name]
    assert end.value.code == 0
    assert "2 tests collected" in capfd.readouterr().out


@pytest.mark.parametrize(
    ("says", "why"),
    [
        ('proves("MISSING", rule="TEA-2", kind="again")', "multiple values for argument 'rule'"),
        ('proves("TEA-2", "again", kind="again")', "multiple values for argument 'kind'"),
        ('proves("TEA-2", "again", "at once")', "too many positional arguments"),
        ('proves("TEA-2", kind="again", twice=True)', "unexpected keyword argument 'twice'"),
        ('still_works("TEA-9", rule="TEA-2")', "multiple values for argument 'rule'"),
        ('still_works("TEA-2", "again")', "too many positional arguments"),
        ('still_works("TEA-2", kind="agian")', "unexpected keyword argument 'kind'"),
    ],
)
def test_a_tag_that_says_two_things_is_wrong_and_credits_no_rule(
    ruled: Path, says: str, why: str
) -> None:
    tag(ruled, says)
    told, wrong = claims(ruled)
    assert [x for x in wrong if x.startswith("test_shop.py::test_two: ") and why in x] == wrong
    assert len(wrong) == 1
    assert told[0] == ".: 1 of 12 questions claimed, 11 not tested"


@pytest.mark.parametrize("languages", ["", None, "[python]\nfiles = ['.py']\ntags = 'python'\n"])
def test_what_could_not_be_collected_is_never_told_as_not_tested(
    ruled: Path, languages: str | None
) -> None:
    file = ruled / ".tellback/languages.toml"
    file.unlink() if languages is None else file.write_text(languages, "utf-8")
    told, (wrong,) = claims(ruled)
    assert not told
    assert ".tellback/languages.toml" in wrong
    assert "No claim could be collected" in wrong
    done = tellback("claims", at=ruled)
    assert done.returncode == 1
    assert "not tested" not in done.stdout


def test_a_part_whose_tests_nobody_looks_at_is_wrong(ruled: Path) -> None:
    (ruled / "more").mkdir()
    (ruled / "more/test_more.py").write_text("def test_more():\n    pass\n", "utf-8")
    change(ruled / ".tellback/languages.toml", 'suite = ["test_shop.py"]', 'suite = ["more"]')
    told, (wrong,) = claims(ruled)
    assert not told
    assert "No claim could be collected" in wrong
    assert "test_shop.py" in wrong


def test_filtered_collection_reports_no_totals(ruled: Path) -> None:
    with (ruled / "pytest.ini").open("a") as config:
        config.write("addopts = -k test_two\n")
    told, errors = claims(ruled)
    assert not told
    assert errors


@pytest.mark.parametrize(
    "again",
    ['proves("TEA-1", kind="very much")', 'proves("TEA-1", "very much")'],
)
@pytest.mark.parametrize("cases", [False, True])
def test_the_same_tag_twice_on_one_test_is_wrong_and_told_once(
    ruled: Path, again: str, *, cases: bool
) -> None:
    many = "@pytest.mark.parametrize('cups', [7, 8])\ndef test_too_many(cups"
    if cases:
        change(ruled / "test_shop.py", "def test_too_many(", many)
    change(
        ruled / "test_shop.py", "@pytest.mark.proves", f"@pytest.mark.{again}\n@pytest.mark.proves"
    )
    told, (wrong,) = claims(ruled)
    assert wrong.startswith("test_shop.py::test_too_many: ")
    assert "the same tag twice" in wrong
    assert told[0] == ".: 1 of 12 questions claimed, 11 not tested"


def test_picking_only_some_tests_stops_before_any_tag_is_told(ruled: Path, play: Play) -> None:
    assert len(play(tags, "test_shop.py")) == 1
    assert play(tags, "-k", "test_two", "test_shop.py") == []
    (ruled / "pytest.ini").write_text(f"{MARKERS.lstrip()}addopts = -k test_too_many\n", "utf-8")
    told, (wrong,) = claims(ruled)
    assert not told
    assert "1 deselected" in wrong


def test_a_filter_ends_the_search_and_says_why(
    play: Play, capsys: pytest.CaptureFixture[str]
) -> None:
    play(tags, "test_shop.py", "-k", "test_two")
    assert "Incomplete collection: tests were deselected" in capsys.readouterr().out


def test_a_plugin_that_leaves_out_nothing_ends_no_search(
    ruled: Path, play: Play, capsys: pytest.CaptureFixture[str]
) -> None:
    says = (
        "def pytest_collection_modifyitems(config):\n    config.hook.pytest_deselected(items=[])\n"
    )
    (ruled / "conftest.py").write_text(says)
    (found,) = play(tags, "test_shop.py")
    assert found["tag"]["test"] == "test_shop.py::test_too_many"
    assert "Incomplete collection" not in capsys.readouterr().out


MORE = """
@pytest.mark.proves("TEA-1", kind="again")
def test_more():
    pass
"""


def another(ruled: Path, before: str = "") -> None:
    """Add a second file of tests, with a claim of its own."""
    (ruled / "test_more.py").write_text(f"import pytest\n{before}\n{MORE}", "utf-8")
    change(ruled / ".tellback/languages.toml", 'suite = ["test_shop.py"]', 'suite = ["."]')


@pytest.mark.parametrize(
    ("file", "says"),
    [
        ("pytest.ini", f"{MARKERS.lstrip()}addopts = --ignore=test_more.py\n"),
        ("pytest.ini", f"{MARKERS.lstrip()}addopts = --ignore-glob=*more*\n"),
        ("pytest.ini", f"{MARKERS.lstrip()}python_files = test_shop.py\n"),
        ("pytest.ini", f"{MARKERS.lstrip()}python_functions = test_t*\n"),
        ("conftest.py", 'collect_ignore = ["test_more.py"]\n'),
        (
            "conftest.py",
            "def pytest_collection_modifyitems(items):\n    del items[0]\n",
        ),
    ],
)
def test_a_test_that_the_project_hides_stops_the_count(ruled: Path, file: str, says: str) -> None:
    another(ruled)
    (ruled / file).write_text(says, "utf-8")
    told, (wrong,) = claims(ruled)
    assert not told
    assert "pytest left out test_more.py::test_more" in wrong


@pytest.mark.parametrize(
    "before", ['pytest.skip("not now", allow_module_level=True)', 'pytest.importorskip("no_such")']
)
def test_a_file_that_skips_itself_stops_the_count(ruled: Path, before: str) -> None:
    another(ruled, before)
    told, (wrong,) = claims(ruled)
    assert not told
    assert "pytest left out test_more.py::test_more" in wrong


def test_one_case_that_a_plugin_takes_away_stops_the_count(ruled: Path) -> None:
    another(ruled)
    cases = '@pytest.mark.parametrize("cups", [1, 2])\ndef test_more(cups)'
    change(ruled / "test_more.py", "def test_more()", cases)
    (ruled / "conftest.py").write_text(
        "def pytest_collection_modifyitems(items):\n    items.pop(1)\n", "utf-8"
    )
    told, (wrong,) = claims(ruled)
    assert not told
    assert "pytest left out test_more.py::test_more[" in wrong


def test_a_hidden_test_in_a_class_is_named_with_its_class(
    ruled: Path, play: Play, capsys: pytest.CaptureFixture[str]
) -> None:
    another(ruled)
    (ruled / "pytest.ini").write_text(f"{MARKERS.lstrip()}python_classes = Shop*\n", "utf-8")
    (ruled / "cups_test.py").write_text("class TestCups:\n    def test_a(self):\n        pass\n")
    (ruled / "more_test.py").write_text("def test_b():\n    pass\n", "utf-8")
    told, (wrong,) = claims(ruled)
    assert not told
    assert "pytest left out cups_test.py::TestCups::test_a." in wrong
    assert play(tags, ".") == []
    assert "pytest left out cups_test.py::TestCups::test_a " in capsys.readouterr().out


def test_what_is_no_test_or_is_lent_to_another_class_stops_nothing(ruled: Path, play: Play) -> None:
    another(ruled)
    lent = """
class Lent:
    def test_lent(self):
        def test_inside():
            pass
        test_inside()

class TestTakes(Lent):
    pass
"""
    with (ruled / "test_more.py").open("a", encoding="utf-8") as file:
        file.write(lent)
    (ruled / "helper.py").write_text("def test_helper():\n    pass\n", "utf-8")
    told, wrong = claims(ruled)
    assert not wrong
    assert told[0] == ".: 2 of 12 questions claimed, 10 not tested"
    assert [x["tag"]["kind"] for x in play(tags, ".")] == ["again", "very much"]


def test_a_hidden_test_outside_the_folders_asked_for_stops_nothing(ruled: Path, play: Play) -> None:
    another(ruled)
    assert [x["tag"]["test"] for x in play(tags, "test_shop.py")] == ["test_shop.py::test_too_many"]


def test_a_misspelled_marker_stops_the_count(ruled: Path) -> None:
    change(ruled / "test_shop.py", "pytest.mark.proves(", "pytest.mark.prove(")
    told, (wrong,) = claims(ruled)
    assert not told
    assert "prove" in wrong


def test_an_unrelated_name_cannot_stand_in_for_an_inherited_test(ruled: Path) -> None:
    with (ruled / "test_shop.py").open("a", encoding="utf-8") as file:
        file.write("""
class Base:
    @pytest.mark.proves("TEA-2", kind="very much")
    def test_two(self):
        pass

class TestChild(Base):
    pass
""")
    told, wrong = claims(ruled)
    assert not wrong
    assert "2 of 12" in told[0]
    (ruled / "pytest.ini").write_text(MARKERS.lstrip() + "python_classes = Check*\n", "utf-8")
    told, (error,) = claims(ruled)
    assert not told
    assert "test_shop.py::Base::test_two" in error

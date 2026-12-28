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

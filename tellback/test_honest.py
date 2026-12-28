"""A review never reassures without a reason: what it could not see is said, and said first."""

from pathlib import Path

import pytest

from tellback.branches import branches
from tellback.compare import EMPTY, align, status
from tellback.data import Data
from tellback.evidence import unrun
from tellback.promises import rule_items
from tellback.reader import git
from tellback.steady import lines_moved, moved, shaky, twice, unsure
from tellback.test_compare import step, walk
from tellback.test_review import commit, heard, review
from tellback.test_support import change

GATE = "def test_gate():\n    assert True\n"


def with_gate(shop: Path, before: str = GATE) -> None:
    """The shop with a second file of tests, and a harmless change waiting."""
    lists = shop / ".tellback/languages.toml"
    change(lists, '["test_shop.py"]', '["test_shop.py", "test_gate.py"]')
    (shop / "test_gate.py").write_text(before, "utf-8")
    commit(shop, "A shop")
    change(shop / "prices.json", '{"tea": 2}', '{"tea": 2 }')


def levels(told: Data) -> dict[str, str]:
    return {x["says"]: x["level"] for x in told["attention"]}


@pytest.mark.parametrize(
    "now",
    [
        pytest.param("import nothing_here\n", id="a_file_that_can_not_be_loaded"),
        pytest.param("import os\n\ndef test_gate():\n    os._exit(3)\n", id="a_program_that_dies"),
    ],
)
def test_tel1_new_tests_that_stopped_early_stop_the_review(shop: Path, now: str) -> None:
    with_gate(shop)
    (shop / "test_gate.py").write_text(now, "utf-8")
    told, _ = heard(shop)
    assert not told["evidence"]["head"]["complete"]
    assert told["attention"][0]["level"] == "stop"
    assert told["attention"][0]["says"].startswith("The new code's tests stopped early")


def test_tel1_a_project_that_names_no_tests_is_not_called_fine(shop: Path) -> None:
    change(shop / ".tellback/languages.toml", 'suite = ["test_shop.py"]', "suite = []")
    commit(shop, "A shop")
    change(shop / "prices.json", '{"tea": 2}', '{"tea": 2 }')
    told, _ = heard(shop)
    assert levels(told)["No tests are named to run, so nothing says whether any pass"] == "check"


def test_tel1_a_test_that_is_skipped_now_is_pointed_out(shop: Path) -> None:
    with_gate(shop)
    skipped = "import pytest\n\n\n@pytest.mark.skip(reason='later')\n" + GATE
    (shop / "test_gate.py").write_text(skipped, "utf-8")
    told, _ = heard(shop)
    assert levels(told)["The test test_gate passed before and is skipped now"] == "check"


def test_tel2_a_test_that_only_passed_the_second_time_is_pointed_out(shop: Path) -> None:
    with_gate(shop)
    once = shop.parent / "once"
    text = f"""from pathlib import Path


def test_gate():
    seen = Path({str(once)!r})
    first = not seen.exists()
    seen.touch()
    assert not first
"""
    (shop / "test_gate.py").write_text(text, "utf-8")
    told, _ = heard(shop)
    assert told["evidence"]["head"]["unsteady"] == ["test_gate.py::test_gate"]
    says = "The test test_gate failed once, and passed when it ran again on the new code"
    assert levels(told)[says] == "check"


def test_tel1_a_walkthrough_that_fails_on_both_sides_is_never_dismissed(shop: Path) -> None:
    change(shop / "test_shop.py", "== 4", "== 5")
    commit(shop, "A shop")
    change(shop / "shop.py", "    keep(cups)\n", "    raise PermissionError('not allowed')\n")
    told, _ = heard(shop, quick=True)
    two = walk(told, "Two cups")
    assert two["status"] == "broken"
    assert "the answer" in two["why"]
    assert levels(told)["“Two cups” (Somebody buys tea) fails on both versions"] == "stop"


def test_a_walkthrough_that_nobody_played_is_still_not_compared() -> None:
    way = {"was": EMPTY, "now": EMPTY, "varies": False}
    assert status(way, before=True, after=True, differs=False, affected=False) == "notrun"


@pytest.mark.parametrize(
    ("was", "now"),
    [
        pytest.param("1000000000", "9000000000", id="a_large_amount"),
        pytest.param("'2027-01-01T00:00:00'", "'2099-01-01T00:00:00'", id="a_last_day"),
        pytest.param("'a1b2c3d4'", "'d4c3b2a1'", id="an_owner"),
    ],
)
def test_tel1_a_value_that_looks_like_an_id_but_never_varies_is_a_difference(
    shop: Path, was: str, now: str
) -> None:
    (shop / "till.py").write_text(
        f'"""Till: lends a cup."""\n\n\ndef lend(cups):\n    """Lend."""\n    return {was}\n',
        "utf-8",
    )
    change(shop / "shop.py", "import json\n", "import json\nfrom till import lend\n")
    change(shop / "shop.py", "    keep(cups)\n", "    keep(cups)\n    lend(cups)\n")
    commit(shop, "A shop")
    change(shop / "till.py", was, now)
    two = walk(heard(shop)[0], "Two cups")
    assert two["status"] == "inside"
    assert any(r["is"] == "changed" for r in two["rows"])


def test_an_id_that_is_new_in_every_run_stays_out_of_it() -> None:
    def ran(code: str) -> list[Data]:
        return [step("a", got={"id": code, "at": "2026-12-28T07:00:01"})]

    again = (ran("0b11aa93fe27"), ran("77aa93fe270b"))
    assert align(ran("9f3c2a7b41d0"), ran("41d09f3c2a7b"), again)[0]["is"] == "same"


def test_a_quick_look_says_which_values_it_did_not_compare(shop: Path) -> None:
    commit(shop, "A shop")
    change(shop / "prices.json", '{"tea": 2}', '{"tea": 2 }')
    told, _ = heard(shop, quick=True)
    says = [x["says"] for x in told["ledger"] if not x["done"]]
    assert "Values that look like an id or a time were not compared" in says


@pytest.mark.parametrize(
    ("old", "new", "moved"),
    [
        pytest.param(["sold for 40"] * 2, ["sold for 90"] * 2, True, id="another_amount"),
        pytest.param(["id 41", "id 42"], ["id 43", "id 44"], False, id="new_in_every_run"),
        pytest.param(["took 3 ms"] * 2, ["took 4 ms"] * 2, False, id="how_long_it_took"),
        pytest.param(["sold tea"] * 2, ["sold tea"] * 2, False, id="the_same_line"),
    ],
)
def test_tel1_a_number_in_the_log_counts_only_if_each_version_repeats_it(
    old: list[str], new: list[str], *, moved: bool
) -> None:
    runs = ([[x] for x in old], [[x] for x in new])
    assert lines_moved(*runs) == (([new[0]], [old[0]]) if moved else ([], []))


def test_a_reworded_rule_is_not_judged_by_tests_that_did_not_run() -> None:
    rule = {"component": ".", "key": "A-1", "is": "changed", "tests": None, "test_changed": False}
    assert list(rule_items({"rules": [rule], "unrun": {}})) == []


def test_only_a_file_of_tests_is_left_out_of_the_lines_nobody_ran(shop: Path) -> None:
    (shop / "latest_prices.py").write_text("X = 1\n", "utf-8")
    commit(shop, "A shop")
    (shop / "latest_prices.py").write_text("X = 1\n\n\ndef f():\n    return 2\n", "utf-8")
    assert heard(shop)[0]["unrun"] == {"latest_prices.py": "5"}


def test_a_reviewers_own_file_runs_in_a_quick_look_too(
    shop: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    commit(shop, "A shop")
    extra = shop.parent / "test_mine.py"
    extra.write_text("def test_mine():\n    assert False\n", "utf-8")
    words = ("HEAD", "--quick", "--extra-tests", str(extra), "--save", str(shop.parent / "x.html"))
    assert review(shop, monkeypatch, *words) == 0
    assert "stop: A reviewer's check fails: test_mine.py::test_mine" in capsys.readouterr().out


@pytest.mark.parametrize("words", [("nowhere",), ("HEAD", "nowhere")])
def test_a_name_that_git_does_not_know_is_refused(
    shop: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    words: tuple[str, ...],
) -> None:
    commit(shop, "A shop")
    refused = 2
    assert review(shop, monkeypatch, *words, "--quick", "--save", "x.html") == refused
    assert "There is no commit or branch called nowhere here" in capsys.readouterr().err


def test_a_pushed_branch_that_is_ahead_of_the_one_here_is_listed_too(shop: Path) -> None:
    git(shop, "checkout", "-q", "-b", "main")
    commit(shop, "A shop")
    git(shop, "checkout", "-q", "-b", "dearer")
    change(shop / "prices.json", "2", "3")
    commit(shop, "Three")
    git(shop, "checkout", "-q", "-b", "later")
    change(shop / "prices.json", "3", "4")
    commit(shop, "Four")
    git(shop, "update-ref", "refs/remotes/origin/dearer", "later")
    git(shop, "checkout", "-q", "main")
    git(shop, "branch", "-qD", "later")
    got = {b["name"]: b["commits"] for b in branches(shop, "main", str)}
    assert got == {"dearer": 1, "origin/dearer": 2}


def test_tel2_a_kept_run_of_the_old_code_is_not_used_for_another_commit(shop: Path) -> None:
    with_gate(shop)
    first, _ = heard(shop)
    (shop / "test_gate.py").write_text(GATE.replace("test_gate", "test_wall"), "utf-8")
    commit(shop, "Another old code")
    second, _ = heard(shop)
    names = [{c["id"] for c in told["evidence"]["base"]["cases"]} for told in (first, second)]
    assert "test_gate.py::test_gate" in names[0]
    assert "test_gate.py::test_gate" not in names[1]
    assert "test_gate.py::test_wall" in names[1]


def test_the_rest_of_a_signature_is_not_a_line_that_no_test_ran(tmp_path: Path) -> None:
    text = "def f(\n    a: int, b: str\n) -> bool:\n    return bool(a)\n"
    (tmp_path / "a.py").write_text(text, "utf-8")
    ran: Data = {"runs": [{"ran": {"a.py": [4, 4]}, "elsewhere": {}}]}
    assert unrun(tmp_path, {"a.py": {1, 2, 3, 4}}, ran) == {}


def test_a_value_that_the_old_code_varies_too_is_no_difference() -> None:
    def ran(waiting: int, calls: str) -> list[Data]:
        return [step("a", saved=[{"now": waiting}], calls=[[calls, ""]])]

    again = (ran(1, "sell"), ran(1, "sell"), ran(2, "sell"), ran(2, "sell"))
    assert align(ran(1, "sell"), ran(2, "sell"), again)[0]["is"] == "same"
    both = (ran(2, "sell"), ran(1, "lend"))
    assert align(ran(1, "sell"), ran(2, "lend"), both)[0]["what"] == ["calls"]


def test_a_value_that_only_the_new_code_varies_is_a_difference() -> None:
    def ran(waiting: int) -> list[Data]:
        return [step("a", saved=[{"now": waiting}])]

    again = (ran(1), ran(1), ran(1), ran(2))
    assert align(ran(1), ran(2), again)[0]["what"] == ["saved"]


def test_what_is_there_in_either_order_is_said_to_differ_from_run_to_run() -> None:
    def ran(there: str) -> dict[str, Data]:
        return {"t": {"looks": [{"returned": there}], "log": []}}

    old, new = [ran("tea, milk"), ran("milk, tea")], [ran("milk, tea"), ran("milk, tea")]
    assert shaky("t", old, new) == ["there"]
    assert shaky("t", old[:1] * 2, new) == []
    way = {"was": {**EMPTY, "result": "passed", "there": "tea, milk"},
           "now": {**EMPTY, "result": "passed", "there": "milk, tea"},
           "varies": False, "shaky": ["there"]}  # fmt: skip
    assert status(way, before=True, after=True, differs=False, affected=False) == "same"


def test_ids_are_not_compared_when_there_are_more_of_them_in_one_run() -> None:
    assert not moved(("a1b2c3d4", "a1b2c3d4 0b11aa93"), ("d4c3b2a1", "d4c3b2a1"))


def test_the_log_of_a_walkthrough_that_varies_says_nothing() -> None:
    def ran(line: str) -> dict[str, Data]:
        return {"t": {"log": [{"what": line}]}}

    one: Data = {"test": "t", "varies": True, "added": [], "gone": []}
    sold, lent = (ran("sold"), ran("lent")), (ran("sold"), ran("lent"))
    twice([one], sold, lent)
    assert one["added"] == []
    twice([one := {**one, "varies": False}], sold, lent)
    assert (one["added"], one["gone"]) == (["lent"], ["sold"])


def test_an_ending_is_played_again_until_the_old_code_is_seen_to_vary_it() -> None:
    def ran(there: str) -> dict[str, Data]:
        return {"a.py::t[1]": {"looks": [{"returned": there}]}}

    old, new = [ran("tea")] * 3, [ran("milk")] * 3
    assert unsure(old, new) == ["a.py::t"]
    assert unsure([*old, ran("milk")], new) == []
    assert unsure(old, old) == []

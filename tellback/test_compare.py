"""What a change does to each walkthrough, seen in two recordings of it."""

from pathlib import Path

from tellback.compare import EMPTY, align, outline, reasons, short, status
from tellback.data import Data
from tellback.test_review import commit, heard
from tellback.test_support import change


def walk(told: Data, title: str) -> Data:
    return next(w for w in told["walks"] if w["title"] == title)


def step(fn: str, **more: object) -> Data:
    return {"station": ".", "fn": fn, "got": {}, "gave": None, "returned": "", "carried": "",
            "raised": "", "checks": [], "saved": {}, "calls": [], **more}  # fmt: skip


def test_steps_are_lined_up_and_what_differs_is_named() -> None:
    rows = align(
        [step("a"), step("b", returned="4"), step("c")],
        [step("a"), step("b", returned="6"), step("d"), step("c")],
    )
    assert [(r["is"], r["was"], r["now"]) for r in rows] == [
        ("same", 0, 0),
        ("changed", 1, 1),
        ("added", None, 2),
        ("same", 2, 3),
    ]
    assert rows[1]["what"] == ["returned"]


def test_a_step_that_went_away_is_shown_as_removed() -> None:
    rows = align([step("a"), step("b")], [step("a")])
    assert [(r["is"], r["was"], r["now"]) for r in rows] == [("same", 0, 0), ("removed", 1, None)]


def test_what_is_new_in_every_run_is_no_difference(tmp_path: Path) -> None:
    was = {"id": "9f3c2a7b41d0", "at": "2026-12-28T07:00:01", "in": f"{tmp_path}/x"}
    now = {"id": "0b11aa93fe27", "at": "2026-12-28T09:30:44", "in": f"{tmp_path}/y"}
    old, new = step("a", got=was), step("a", got=now)
    assert align([old], [new])[0]["is"] == "same"


def test_another_number_is_a_difference() -> None:
    assert align([step("a", got={"cups": 2})], [step("a", got={"cups": 3})])[0]["what"] == ["got"]


def test_a_step_keeps_what_ran_inside_it_and_in_the_parts_it_asked() -> None:
    inner = {"fn": "in", "file": "a.py", "ran": [9], "checks": [{"says": "x is 1", "yes": True}]}
    asked = {"fn": "ask", "file": "b.py", "station": "b", "ran": [3], "returned": "yes"}
    whole = {"no": "1", "station": ".", "fn": "a", "file": "a.py", "code": "a.py#a", "says": "",
             "ran": [5], "got": {}, "returned": "ok", "carried": "", "checks": [],
             "state": {"n": [1, 2]}, "inner": [inner], "asked": [asked]}  # fmt: skip
    got = outline(whole, {"a.py#a": {"start": 4, "text": "def a():\n    b()\n    c()"}})
    assert got["ran"] == {"a.py": [5, 9], "b.py": [3]}
    assert got["checks"] == [["x is 1", True]]
    assert got["calls"] == [["in", ""], ["b: ask", "yes"]]
    assert (got["first"], got["last"], got["saved"]) == (4, 6, {"n": [1, 2]})


def test_a_walkthrough_that_answers_another_way_is_shown_before_and_after(shop: Path) -> None:
    commit(shop, "A shop")
    change(shop / "prices.json", "2", "3")
    change(shop / "test_shop.py", "== 4", ">= 4")
    told, _ = heard(shop)
    two = walk(told, "Two cups")
    assert two["status"] == "differs"
    assert "the answer" in two["why"]
    assert two["before"]
    assert two["after"]
    changed = [r for r in two["rows"] if r["is"] == "changed"]
    assert any("returned" in r["what"] for r in changed)
    assert told["walks"][0]["title"] == "Two cups"
    assert walk(told, "More than the pot holds")["status"] == "same"


def test_a_walkthrough_that_runs_changed_code_and_ends_the_same_is_affected(shop: Path) -> None:
    commit(shop, "A shop")
    change(shop / "shop.py", "    keep(cups)\n", "    keep(int(cups))\n")
    told, _ = heard(shop)
    two = walk(told, "Two cups")
    assert two["status"] == "runs"
    assert two["touched"] >= 1
    assert any(s["changed"] for s in two["after"])
    assert walk(told, "More than the pot holds")["status"] == "same"


def test_a_walkthrough_that_reads_a_changed_file_is_affected(shop: Path) -> None:
    commit(shop, "A shop")
    change(shop / "prices.json", '{"tea": 2}', '{"tea": 2 }')
    told, _ = heard(shop)
    two = walk(told, "Two cups")
    assert two["status"] == "runs"
    assert "reads prices.json" in two["why"]


def test_a_walkthrough_that_now_fails_comes_first(shop: Path) -> None:
    commit(shop, "A shop")
    change(shop / "shop.py", "MAX_CUPS = 5", "MAX_CUPS = 1")
    told, _ = heard(shop)
    assert (told["walks"][0]["title"], told["walks"][0]["status"]) == ("Two cups", "fails")


def test_a_quick_look_plays_the_walkthroughs_and_no_suite(shop: Path) -> None:
    commit(shop, "A shop")
    change(shop / "prices.json", "2", "3")
    told, said = heard(shop, quick=True)
    assert told["quick"]
    assert told["evidence"]["head"]["cases"] == []
    assert not any(x.startswith(("Base suite", "Head suite")) for x in said)
    assert walk(told, "Two cups")["status"] == "fails"


def test_the_old_tests_are_measured_once_and_used_again(shop: Path) -> None:
    commit(shop, "A shop")
    change(shop / "prices.json", '{"tea": 2}', '{"tea": 2 }')
    first, once = heard(shop)
    again, twice = heard(shop)
    assert any(x.startswith("Base suite: Running") for x in once)
    assert not any(x.startswith("Base suite: Running") for x in twice)
    assert any(x.startswith("Base suite: unchanged since") for x in twice)
    assert len(again["evidence"]["base"]["cases"]) == len(first["evidence"]["base"]["cases"])
    _, forced = heard(shop, fresh=True)
    assert any(x.startswith("Base suite: Running") for x in forced)


def test_a_failure_while_both_suites_ran_is_checked_alone(shop: Path) -> None:
    commit(shop, "A shop")
    change(shop / "shop.py", "MAX_CUPS = 5", "MAX_CUPS = 1")
    told, said = heard(shop)
    assert "Head suite: Running again on its own, since a test failed while both ran" in said
    assert not any(x.startswith("Base suite: Running again") for x in said)
    assert "failed" in [c["status"] for c in told["evidence"]["head"]["cases"]]


def test_a_time_with_a_fraction_is_new_in_every_run() -> None:
    was = step("a", calls=[["clock.now", "1798447141.4233885"]])
    now = step("a", calls=[["clock.now", "1798447153.4629147"]])
    assert align([was], [now])[0]["is"] == "same"


def test_the_same_end_reached_another_way_is_told_apart(shop: Path) -> None:
    commit(shop, "A shop")
    price = 'json.loads(Path("prices.json").read_text())["tea"]'
    change(shop / "shop.py", f'"total": cups * {price}', '"total": price(cups)')
    helper = f"def price(cups):\n    return cups * {price}\n\n\ndef sold():"
    change(shop / "shop.py", "def sold():", helper)
    told, _ = heard(shop)
    assert walk(told, "Two cups")["status"] == "inside"
    says = [x["says"] for x in told["attention"]]
    assert "1 walkthrough ends the same, but gets there another way" in says
    assert not any("Two cups" in x for x in says)


def test_a_random_code_in_capitals_is_new_in_every_run() -> None:
    was = step("pair", carried="the code PAIR-C8728E87 from a new lamp")
    now = step("pair", carried="the code PAIR-6EFAD74C from a new lamp")
    assert [r["is"] for r in align([was], [now])] == ["same"]


def test_a_value_without_words_is_still_said_in_one_line() -> None:
    assert (short(None), short(""), short({"$type": "Door"})) == ("", "", "Door")
    assert short({"cups": 2}) == '{"cups": 2}'


def test_new_log_lines_are_a_reason_to_look() -> None:
    way = {"was": EMPTY, "now": EMPTY, "added": ["sold"], "gone": []}
    assert reasons(way, [], 0, []) == ["log lines"]


def test_a_walkthrough_on_one_side_only_or_passing_on_neither() -> None:
    way = {"was": EMPTY, "now": EMPTY, "varies": False}
    facts = {"differs": False, "affected": False}
    assert status(way, before=False, after=True, **facts) == "new"
    assert status(way, before=True, after=False, **facts) == "gone"
    assert status(way, before=True, after=True, **facts) == "notrun"

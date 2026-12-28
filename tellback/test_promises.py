"""Changed rules, lines that no test ran, and what a review could not check."""

from pathlib import Path

from tellback.data import Data
from tellback.evidence import unrun
from tellback.fields import read
from tellback.promises import note, rule_items, walk_items
from tellback.promises import test_items as suite_items
from tellback.test_review import commit, heard
from tellback.test_support import change

RULES = """# Shop

| | |
|---|---|
| Name | Shop |

| Rule | What must hold |
|---|---|
| SHOP-1 | It sells at most five cups |
| SHOP-2 | It writes down what it sold |
"""


def shop_with_rules(shop: Path) -> None:
    (shop / "SPEC.md").write_text(RULES, "utf-8")
    text = (shop / "test_shop.py").read_text("utf-8")
    (shop / "test_shop.py").write_text(text.replace("def test_two", "def test_shop2_two"), "utf-8")
    commit(shop, "A shop")


def says(told: Data) -> str:
    return "\n".join(f"{x['level']}: {x['says']}" for x in told["attention"])


def test_added_reworded_and_removed_rules_are_named_with_their_tests(shop: Path) -> None:
    shop_with_rules(shop)
    change(shop / "SPEC.md", "It writes down what it sold", "It writes down each cup it sold")
    change(shop / "SPEC.md", "| SHOP-1 | It sells at most five cups |\n", "")
    change(shop / "SPEC.md", "cup it sold |\n", "cup it sold |\n| SHOP-3 | Tea costs two |\n")
    told, _ = heard(shop)
    found = {r["key"]: r for r in told["rules"]}
    assert (found["SHOP-1"]["is"], found["SHOP-3"]["is"]) == ("removed", "added")
    assert found["SHOP-2"]["is"] == "changed"
    assert found["SHOP-2"]["was"] == "It writes down what it sold"
    assert [t[1] for t in found["SHOP-2"]["tests"]] == ["passed"]
    assert not found["SHOP-2"]["test_changed"]
    assert "SHOP-3 has no test" in says(told)
    assert "SHOP-2 was reworded, and no test of it changed" in says(told)
    assert "SHOP-1 was removed" in says(told)


def test_new_lines_that_no_test_runs_are_pointed_out(shop: Path) -> None:
    commit(shop, "A shop")
    nine = '    if cups == 7:\n        return {"status": "failed", "total": 0}\n    keep(cups)\n'
    change(shop / "shop.py", "    keep(cups)\n", nine)
    told, _ = heard(shop)
    assert told["unrun"] == {"shop.py": "21"}
    assert "no test runs shop.py line 21" in says(told)


def test_only_lines_inside_a_function_are_expected_to_run(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("X = 1\n\n\ndef f():\n    # why\n    return X\n", "utf-8")
    (tmp_path / "bad.py").write_text("def (", "utf-8")
    batch: Data = {"runs": [{"ran": {}, "elsewhere": {}}]}
    added = {"a.py": {1, 4, 5, 6}, "bad.py": {1}, "gone.py": {1}, "notes.md": {1}}
    assert unrun(tmp_path, added, batch) == {"a.py": "6"}
    ran: Data = {"runs": [{"ran": {"a.py": [6, 6]}, "elsewhere": {}}]}
    assert unrun(tmp_path, added, ran) == {}


def test_a_change_that_breaks_a_walkthrough_stops_the_review(shop: Path) -> None:
    commit(shop, "A shop")
    change(shop / "shop.py", "MAX_CUPS = 5", "MAX_CUPS = 1")
    told, _ = heard(shop)
    first = told["attention"][0]
    assert (first["level"], first["go"]["view"]) == ("stop", "walks")
    assert "Two cups" in first["says"]
    done = {x["says"]: x["done"] for x in told["ledger"]}
    assert done["2 walkthroughs were played on the old and on the new code"]
    assert not done["Nothing says what was asked for, so nothing here checks it"]


def test_a_quick_look_says_that_tests_did_not_run(shop: Path) -> None:
    commit(shop, "A shop")
    change(shop / "prices.json", '{"tea": 2}', '{"tea": 2 }')
    told, _ = heard(shop, quick=True)
    assert any(not x["done"] and "tests were not run" in x["says"] for x in told["ledger"])
    assert told["unrun"] == {}


def test_a_change_note_is_drafted_with_its_sources(shop: Path) -> None:
    shop_with_rules(shop)
    change(shop / "shop.py", "    keep(cups)\n", "    keep(int(cups))\n")
    told, _ = heard(shop)
    draft = read(note(told))
    assert [x["source"] for x in draft["fields"]["Touches"]] == ["code"]
    assert draft["fields"]["Touches"][0]["from"] == "shop.py"
    assert {x["source"] for x in draft["fields"]["Must not change"]} == {"assumed"}
    assert set(draft["fields"]) >= {"Want", "Failure", "Proof", "Examples"}
    assert told["note"] == note(told)


def test_what_the_walkthroughs_call_now_and_did_not_before_is_named(shop: Path) -> None:
    commit(shop, "A shop")
    price = 'json.loads(Path("prices.json").read_text())["tea"]'
    change(shop / "shop.py", f'"total": cups * {price}', '"total": price(cups)')
    helper = f"def price(cups):\n    return cups * {price}\n\n\ndef sold():"
    change(shop / "shop.py", "def sold():", helper)
    told, _ = heard(shop)
    item = next(x for x in told["attention"] if "another way" in x["says"])
    assert item["why"].startswith("1 now also calls price")


def test_what_is_gone_or_fails_a_check_of_the_reviewer_is_on_the_list() -> None:
    old = {"complete": True, "cases": [{"id": "t.py::test_a", "status": "passed"}]}
    new: Data = {"complete": True, "cases": []}
    probe: Data = {"cases": [{"id": "p.py::test_b", "status": "failed"}]}
    probe["cases"].append({"id": "p.py::test_c", "status": "passed"})
    told: Data = {"evidence": {"base": old, "head": new, "probe": probe}}
    assert [x["says"] for x in suite_items(told)] == [
        "A reviewer's check fails: p.py::test_b",
        "The test test_a is gone",
    ]
    walk_gone: Data = {"status": "gone", "title": "Tea", "scenario": "Shop", "why": [], "test": "t"}
    assert [x["says"] for x in walk_items({"walks": [walk_gone]})] == [
        "“Tea” (Shop) is no longer played"
    ]


def test_a_reworded_rule_whose_test_changed_asks_for_nothing() -> None:
    rule = {"component": ".", "key": "A-1", "is": "changed", "tests": ["t"], "test_changed": True}
    assert list(rule_items({"rules": [rule], "unrun": {}})) == []

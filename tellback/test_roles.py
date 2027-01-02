"""A project's own lists of file roles and requirements, and what is wrong with them."""

from pathlib import Path

import pytest

from tellback.data import Data
from tellback.roles import checked, classify, relationships, rules
from tellback.traceability import matrix


def test_without_a_list_there_are_no_rules(tmp_path: Path) -> None:
    assert rules(tmp_path) == []


@pytest.mark.parametrize("text", ["[[rules]]\n", 'rule = "all"\n'])
def test_a_list_that_is_not_one_of_rules_is_refused(tmp_path: Path, text: str) -> None:
    (tmp_path / ".tellback").mkdir()
    (tmp_path / ".tellback/files.toml").write_text(text, "utf-8")
    with pytest.raises(ValueError, match=r"Use \[\[rule\]\]"):
        rules(tmp_path)


@pytest.mark.parametrize(
    ("entry", "says"),
    [
        ({"role": "tests"}, "needs paths and a valid role"),
        ({"role": "tests", "paths": [1]}, "needs paths and a valid role"),
        ({"role": "nothing", "paths": ["a"]}, "needs paths and a valid role"),
        ({"role": "tests", "paths": ["a"], "consumers": "b"}, "consumers must list"),
        ({"role": "tests", "paths": ["a"], "provides": [""]}, "provides must list"),
        ({"role": "tests", "paths": ["a"], "provider": 4}, "provider must be"),
    ],
)
def test_a_rule_that_can_not_be_used_says_why(entry: Data, says: str) -> None:
    with pytest.raises(ValueError, match=says):
        checked(entry)


REQUIREMENT = '[[requirement]]\ncomponent = "shop"\nid = "ORD-1"\ntext = "one"\n'
GROUP = '[[group]]\nname = "g"\ncomponent = "shop"\n'


@pytest.mark.parametrize(
    ("text", "says"),
    [
        (REQUIREMENT + REQUIREMENT, "duplicate requirement"),
        (REQUIREMENT.replace("shop", "nowhere"), "Unknown component"),
        (REQUIREMENT + GROUP + 'requirements = ["ORD-1"]\n', "test IDs or runner tags"),
        (REQUIREMENT + GROUP + 'requirements = ["ORD-2"]\ncases = ["*"]\n', "Unknown requirement"),
    ],
)
def test_a_requirement_list_that_does_not_fit_says_why(
    tmp_path: Path, text: str, says: str
) -> None:
    (tmp_path / ".tellback").mkdir()
    (tmp_path / ".tellback/specs.toml").write_text(text, "utf-8")
    with pytest.raises(ValueError, match=says):
        matrix(tmp_path, {"shop": {"rules": []}}, [])


def test_a_test_is_linked_once_and_only_where_it_fits(tmp_path: Path) -> None:
    (tmp_path / ".tellback").mkdir()
    text = REQUIREMENT + GROUP + 'requirements = ["ORD-1"]\ntags = ["money"]\n'
    (tmp_path / ".tellback/specs.toml").write_text(text, "utf-8")
    cases: list[Data] = [{"id": "test_a.py::test_ord1_x"}, {"id": "test_a.py::test_other"}]
    (row,) = matrix(tmp_path, {"shop": {"rules": []}}, cases)
    assert row["matches"] == [[0, ["Test ID"]]]


@pytest.mark.parametrize(
    ("path", "role"),
    [
        ("shop/test/a.py", "tests"),
        ("fixtures/a.json", "fixture"),
        ("vendor/a.py", "generated"),
        ("legacy/a.py", "archive"),
        ("docs/a.py", "docs"),
        ("notes.md", "docs"),
        ("scripts/a.py", "tools"),
        ("a.schema.json", "contract"),
        ("a.toml", "config"),
        ("proto/a.py", "contract"),
        ("a.proto", "contract"),
        ("ports/a.py", "interface"),
        ("utils/a.py", "helper"),
        ("migrations/a.py", "migration"),
        ("a.py", "runtime"),
        ("a.bin", "other"),
    ],
)
def test_a_file_without_a_rule_goes_by_how_it_is_named(path: str, role: str) -> None:
    assert classify(path, [], test=False)[0] == role


def test_a_contract_is_listed_even_when_nobody_says_who_owns_it(tmp_path: Path) -> None:
    listed = [["a.proto", "shop", "contract", ""], ["b.py", "shop", "runtime", ""]]
    assert list(relationships(tmp_path, listed, [])) == ["a.proto"]


def test_a_rule_says_who_owns_a_contract(tmp_path: Path) -> None:
    listed = [["a.proto", "shop", "contract", ""]]
    said: list[Data] = [{"role": "contract", "paths": ["*.proto"], "provider": "orders"}]
    link = relationships(tmp_path, listed, said)["a.proto"]
    assert (link["provider"], link["source"]) == ("orders", ".tellback/files.toml")

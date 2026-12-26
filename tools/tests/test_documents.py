"""Spec, link and wording checks."""

from pathlib import Path

import pytest

from tools.checks.documents import check_claims, check_specs
from tools.checks.result import Context
from tools.tests.helpers import two_folders, write


def problems(root: Path) -> str:
    context = Context(root)
    findings = (*check_specs(context).findings, *check_claims(context).findings)
    return "\n".join(map(str, findings))


CODE = {"gate/decide.py": "x = 1\n", "gate/test_decide.py": "def test_gate1_holds(): pass\n"}


def test_tol1_rules_with_tests_pass(tmp_path: Path) -> None:
    write(tmp_path, two_folders() | CODE | {"a.md": "[g](gate/SPEC.md) [w](https://x.invalid)\n"})

    assert problems(tmp_path) == ""


def test_tol1_a_folder_with_no_code_needs_no_tests_yet(tmp_path: Path) -> None:
    assert problems(write(tmp_path, two_folders())) == ""


def test_tol1_a_rule_without_a_test_is_refused(tmp_path: Path) -> None:
    write(tmp_path, two_folders() | {"gate/decide.py": "x = 1\n"})

    assert "GATE-1 has code but no test" in problems(tmp_path)


def test_tol1_a_test_naming_an_unknown_rule_is_refused(tmp_path: Path) -> None:
    write(tmp_path, two_folders() | CODE | {"gate/test_more.py": "def test_gate9_x(): pass\n"})

    assert "names GATE-9, which no SPEC.md defines" in problems(tmp_path)


def test_tol3_a_dead_link_is_refused(tmp_path: Path) -> None:
    write(tmp_path, two_folders() | {"a.md": "[gone](gate/nothing.md#top)\n"})

    assert "a.md:1: link to gate/nothing.md" in problems(tmp_path)


@pytest.mark.parametrize(
    "claim", ["The board is safe.", "A waterproof case.", "It is fully tested."]
)
def test_tol3_a_claim_without_evidence_is_refused(tmp_path: Path, claim: str) -> None:
    write(tmp_path, two_folders() | {"a.md": claim + "\n"})

    assert "claims more than was shown" in problems(tmp_path)


@pytest.mark.parametrize("line", ["It is not waterproof.", "Never say it is safe.", "`is safe`"])
def test_tol3_denials_and_quoted_words_are_allowed(tmp_path: Path, line: str) -> None:
    write(tmp_path, two_folders() | {"a.md": line + "\n"})

    assert problems(tmp_path) == ""


def test_tol3_a_must_never_list_may_name_the_claim(tmp_path: Path) -> None:
    listed = "## Must never\n\n- Be called safe or waterproof\n\n## Rules\n\nIt is safe.\n"

    found = problems(write(tmp_path, two_folders() | {"a.md": listed}))

    assert "a.md:3" not in found
    assert "a.md:7" in found

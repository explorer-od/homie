"""Regression cases for the change review."""

import ast
from pathlib import Path
from typing import cast

import pytest

from tellback.data import Data
from tellback.evidence import (
    collect,
    edited_cases,
    inside_functions,
    key,
    recall,
    remember,
    summary,
)
from tellback.live import Live
from tellback.sentences import holds
from tellback.traceability import matrix


def test_line_evidence_is_scoped_and_parameterized() -> None:
    runs = [
        {
            "test": f"test_x.py::test_y[{n}]",
            "result": status,
            "took": 0.01,
            "ran": {"a.py": [1, 5, 9, 10]},
            "elsewhere": {"b.py": [1, 4]},
            "output": "private",
        }
        for n, status in enumerate(["passed", "failed"])
    ]
    view = summary(
        {"suite": ["."], "complete": False, "runs": runs},
        {"a.py": {2, 3, 8, 9}, "b.py": {3}, "test_x.py": {6}},
    )
    assert not view["complete"]
    first, second = view["cases"]
    assert first["hits"] == [["a.py", "2-3, 9", False], ["b.py", "3", True]]
    assert second["edited"]
    assert second["status"] == "failed"
    assert first["id"] != second["id"]
    assert "private" not in str(view)


def test_chained_equality_is_never_a_range() -> None:
    assert "all three values are equal" in holds(ast.parse("a == b == c", mode="eval").body)


def test_a_boundary_matches_multiple_groups_once_and_keeps_missing_rules(tmp_path: Path) -> None:
    (tmp_path / ".tellback").mkdir()
    (tmp_path / ".tellback/specs.toml").write_text("""
[[requirement]]
component="shop"
id="SHOP-2"
kind="Boundary"
text="Only the buyer can cancel"
[[group]]
name="Access"
component="shop"
requirements=["SHOP-2"]
tags=["buyer"]
[[group]]
name="Cancellation"
component="shop"
requirements=["SHOP-2"]
cases=["suite.cancel*"]
""")
    parts = {"shop": {"rules": [{"id": "SHOP-1", "says": "Accept one item", "file": "SPEC.md"}]}}
    rows = matrix(tmp_path, parts, [{"id": "suite.cancel[guest]", "tags": ["buyer"]}])
    assert rows[0]["matches"] == []
    assert rows[1]["matches"] == [[0, ["Access", "Cancellation"]]]


def test_a_language_that_can_not_be_measured_is_never_a_complete_run(tmp_path: Path) -> None:
    class Unmeasured:
        def languages(self) -> Data:
            return {".py": {"files": [".py"]}, ".rs": {"files": [".rs"]}}

    live = cast("Live", Unmeasured())
    assert collect(live) == {"suite": [], "complete": False, "runs": []} | {
        "complete": False,
        "runs": [],
    }
    assert collect(live, tmp_path / "test_x.go") == {"suite": [], "complete": False, "runs": []}


def test_only_cases_that_can_be_read_are_matched(tmp_path: Path) -> None:
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    new.mkdir()
    (old / "test_a.py").write_text("class TestA:\n    def test_b(self): pass\n", "utf-8")
    (new / "test_a.py").write_text("class TestA:\n    def test_b(self): return 1\n", "utf-8")
    (new / "test_bad.py").write_text("def (", "utf-8")
    files = [{"file": "test_a.py"}, {"file": "test_bad.py"}]
    assert edited_cases(old, new, files) == ["test_a.py::TestA::test_b"]
    (tmp_path / "c.py").write_text("class A:\n    x = 1\n", "utf-8")
    assert inside_functions(compile((tmp_path / "c.py").read_bytes(), "c.py", "exec")) == set()


@pytest.mark.parametrize(
    ("result", "complete", "kept"),
    [
        pytest.param("passed", True, True, id="a_good_run"),
        pytest.param("failed", True, False, id="a_failed_test"),
        pytest.param("passed", False, False, id="a_run_that_stopped"),
    ],
)
def test_tel2_only_a_finished_run_with_nothing_failed_is_used_again(
    tmp_path: Path, result: str, *, complete: bool, kept: bool
) -> None:
    file = tmp_path / "kept/run.json"
    remember(file, {"complete": complete, "runs": [{"result": result}]})
    assert (recall(file) is not None) is kept


def test_tel2_a_kept_run_belongs_to_everything_that_it_depends_on() -> None:
    assert key(["one commit", "a command"]) == key(["one commit", "a command"])
    assert key(["one commit", "a command"]) != key(["another commit", "a command"])

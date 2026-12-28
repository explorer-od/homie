"""Regression cases for the change review."""

import ast
from pathlib import Path

from tellback.evidence import summary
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

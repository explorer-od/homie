"""Running and reporting checks."""

from pathlib import Path

import pytest

from tools.checks.result import Context, Finding, Result
from tools.checks.runner import ToolMissingError, report, run

CONTEXT = Context(Path())


def test_tol2_a_missing_tool_fails_the_check() -> None:
    def check(_: Context) -> Result:
        raise ToolMissingError("ruff")

    [result] = run({"tidy": check}, CONTEXT)

    assert not result.passed
    assert result.findings[0].rule == "TOL-2"
    assert "ruff" in result.findings[0].problem


def test_tol2_a_crashing_check_fails_and_the_rest_still_run() -> None:
    def broken(_: Context) -> Result:
        raise KeyError("levels")

    def fine(_: Context) -> Result:
        return Result("fine", examined="1 thing")

    results = run({"broken": broken, "fine": fine}, CONTEXT)

    assert [r.passed for r in results] == [False, True]
    assert "KeyError" in results[0].findings[0].problem


def test_tol2_no_checks_is_a_failure() -> None:
    text, code = report([])

    assert code == 1
    assert "no check ran" in text


@pytest.mark.parametrize(("findings", "code"), [((), 0), ((Finding("R", "w", "p", "f"),), 1)])
def test_tol3_report_exit_code_and_summary(findings: tuple[Finding, ...], code: int) -> None:
    text, got = report([Result("one", findings, examined="x")])

    assert got == code
    assert ("all checks passed" in text) is (code == 0)


def test_tol3_a_refusal_names_place_problem_rule_and_fix() -> None:
    text = str(Result("x", (Finding("GATE-4", "a.py:1", "it sends twice", "send once"),)))

    assert text == "FAILED  x\n  a.py:1: it sends twice\n    rule GATE-4. Fix: send once"


def test_tol3_passed_and_not_applicable_lines_say_why() -> None:
    assert str(Result("x", examined="3 files")) == "passed  x: 3 files"
    assert str(Result("x", not_applicable="no schemas yet")) == "n/a     x: no schemas yet"

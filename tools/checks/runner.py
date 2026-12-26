"""Run checks and never report success for one that did not run."""

from collections.abc import Mapping

from tools.checks.result import Check, Context, Finding, Result


class ToolMissingError(Exception):
    """A tool a check needs is not installed."""


def _failed(name: str, problem: str) -> Result:
    fix = "install what it needs with `uv sync`, or repair the check"
    return Result(name, (Finding("TOL-2", name, problem, fix),))


def run(checks: Mapping[str, Check], context: Context) -> list[Result]:
    """Run every check; one that breaks counts as failed."""
    results: list[Result] = []
    for name, check in checks.items():
        try:
            results.append(check(context))
        except ToolMissingError as error:
            results.append(_failed(name, f"a tool it needs is missing: {error}"))
        except Exception as error:  # a broken check must never look like a pass
            results.append(_failed(name, f"the check crashed: {type(error).__name__}: {error}"))
    return results


def report(results: list[Result]) -> tuple[str, int]:
    """Turn results into the printed summary and exit code."""
    if not results:
        return "FAILED: no check ran", 1
    failed = [r.name for r in results if not r.passed]
    summary = f"FAILED: {', '.join(failed)}" if failed else "all checks passed"
    return "\n".join([*map(str, results), "", summary]), 1 if failed else 0

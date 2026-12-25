"""Run checks and never report success for one that did not run."""

from collections.abc import Mapping

from tools.checks.result import Check, Context, Result


class ToolMissingError(Exception):
    pass


def run(checks: Mapping[str, Check], context: Context) -> list[Result]:
    raise NotImplementedError


def report(results: list[Result]) -> tuple[str, int]:
    raise NotImplementedError

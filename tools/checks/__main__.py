"""./check [fast|all|deep] [--base REV] [--root DIR]"""

import argparse
import subprocess
import sys
from pathlib import Path

from tools.checks import boundaries, documents, guard, history, host, later, quality
from tools.checks.result import Check, Context
from tools.checks.runner import report, run

CHECKS: dict[str, Check] = {
    "boundaries": boundaries.check_boundaries,
    "specs": documents.check_specs,
    "wording": documents.check_claims,
    "keys and packages": guard.check_security,
    "tidy": quality.check_tidy,
    "size": quality.check_size,
    "tests": quality.check_tests,
    "formats": later.check_formats,
    "journeys": later.check_journeys,
    "workflows": host.check_workflows,
    "scope": guard.check_scope,
    "test-first": history.check_red,
    "weakened tests": history.check_weakened,
}
SLOW = {"tests", "scope", "test-first", "weakened tests"}


def select(word: str) -> dict[str, Check]:
    """Pick the checks that the word on the command line names."""
    return {n: c for n, c in CHECKS.items() if word == "all" or n not in SLOW}


def _deep(root: Path) -> int:
    """Plant small mistakes in the code and count how many the tests notice."""
    for step in (["run"], ["export-cicd-stats"]):
        done = subprocess.run([sys.executable, "-m", "mutmut", *step], cwd=root, check=False)
        if done.returncode:
            sys.stdout.write("FAILED  deliberate bugs: mutmut did not finish (rule TOL-2)\n")
            return 1
    return subprocess.run(
        [sys.executable, "-m", "tools.checks.mutants"], cwd=root, check=False
    ).returncode


def main(argv: list[str] | None = None) -> int:
    """Run the chosen checks and return the exit code."""
    parser = argparse.ArgumentParser(prog="./check")
    parser.add_argument("word", nargs="?", default="all")
    parser.add_argument("--base", help="compare with this revision")
    parser.add_argument("--root", default=".", type=Path)
    args = parser.parse_args(argv)
    if args.word == "deep":
        return _deep(args.root)
    if args.word not in {"all", "fast"}:
        sys.stderr.write(f"unknown word {args.word}: use fast, all or deep\n")
        return 2
    context = Context(args.root.resolve(), args.base)
    text, code = report(run(select(args.word), context))
    sys.stdout.write(text + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())

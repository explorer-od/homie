"""Formatting, types, size, tests and proof."""

import ast
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from tools.checks import native, repo
from tools.checks.result import Context, Finding, Result
from tools.checks.runner import ToolMissingError

PYTHON = sys.executable
MAX_FILE, MAX_FUNCTION = 400, 60
NO_TESTS = 5  # pytest's exit code


def run_module(
    root: Path, *args: str, env: dict[str, str] | None = None
) -> "subprocess.CompletedProcess[str]":
    """Run a Python tool, and say clearly when it is missing."""
    command = [PYTHON, "-m", *args]
    try:
        done = subprocess.run(
            command, cwd=root, capture_output=True, text=True, check=False, env=env
        )
    except FileNotFoundError as error:
        raise ToolMissingError(PYTHON) from error
    if "No module named" in done.stderr:
        raise ToolMissingError(args[0])
    return done


def _python(root: Path) -> list[str]:
    return [p for p in repo.files(root) if p.endswith(".py") and not p.startswith("docs/")]


def check_tidy(context: Context) -> Result:
    """Lint, format and types are clean, and C files follow their rules."""
    paths = _python(context.root)
    c_files = native.check_native(context)
    if not paths and c_files.not_applicable:
        return Result("tidy", not_applicable="no code yet")
    findings: list[Finding] = list(c_files.findings)
    tools = [
        ("ruff check", ["ruff", "check", "--no-cache", *paths]),
        ("ruff format", ["ruff", "format", "--check", "--no-cache", *paths]),
        ("pyright", ["pyright", *paths]),
    ]
    for tool, args in tools if paths else []:
        done = run_module(context.root, *args)
        if done.returncode:
            detail = (done.stdout + done.stderr).strip()[:2000]
            fix = f"run `uv run {tool}` and repair what it lists"
            findings.append(Finding("HOW-tidy", tool, detail, fix))
    return Result("tidy", tuple(findings), f"{len(paths)} files")


def check_size(context: Context) -> Result:
    """Files and functions stay small."""
    findings: list[Finding] = []
    paths = _python(context.root)
    for path in paths:
        source = (context.root / path).read_text()
        length = len(source.splitlines())
        if length > MAX_FILE:
            problem = f"{length} lines, over {MAX_FILE}"
            findings.append(Finding("HOW-tidy", path, problem, "split it by job"))
        try:
            tree = ast.parse(source)
        except SyntaxError:
            findings.append(Finding("HOW-tidy", path, "cannot be read as Python", "repair it"))
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                size = (node.end_lineno or node.lineno) - node.lineno + 1
                if size > MAX_FUNCTION:
                    problem = f"{node.name} is {size} lines, over {MAX_FUNCTION}"
                    findings.append(Finding("HOW-tidy", path, problem, "split the function"))
    return Result("size", tuple(findings), f"{len(paths)} files")


def _measure(root: Path, scratch: Path) -> tuple[int, str, dict[str, Any]]:
    data, report = scratch / "data", scratch / "report.json"
    run = ["coverage", "run", "--branch", f"--data-file={data}", "--source=."]
    # "." wins over a testpaths setting, so no folder's tests can be left out.
    tests = ["pytest", "-q", "-p", "no:cacheprovider", "--ignore=mutants", "."]
    # Tests of C files build them here, so that what they ran can be counted afterwards.
    made = scratch / "c"
    done = run_module(root, *run, "-m", *tests, env={**os.environ, "NATIVE_C_OUT": str(made)})
    run_module(root, "coverage", "json", f"--data-file={data}", "-o", str(report))
    measured: dict[str, Any] = json.loads(report.read_text())["files"] if report.exists() else {}
    return done.returncode, done.stdout[-3000:], measured | native.measure(root, made)


def _by_folder(
    policy: repo.Policy, code: list[str], measured: dict[str, Any]
) -> tuple[list[Finding], list[str]]:
    totals: dict[str, list[int]] = {}
    findings: list[Finding] = []
    for path in code:
        folder = policy.owner(path)
        if folder is None:
            continue
        total = totals.setdefault(folder, [0, 0])
        if path not in measured:
            total[1] += 1
            findings.append(Finding("HOW-proof", path, "no test loads this file", "test it"))
            continue
        summary = measured[path]["summary"]
        total[0] += summary["covered_lines"] + summary.get("covered_branches", 0)
        total[1] += summary["num_statements"] + summary.get("num_branches", 0)
    seen: list[str] = []
    for folder, (covered, statements) in sorted(totals.items()):
        percent = 100 if not statements else 100 * covered // statements
        needed = policy.lines[policy.folders[folder].level] or 0
        seen.append(f"{folder} {percent}%")
        if percent < needed:
            problem = f"tests run {percent}% of lines and branches, needs {needed}%"
            findings.append(Finding("HOW-proof", folder, problem, "add tests for the rest"))
    return findings, seen


def _counted(root: Path, path: str) -> bool:
    """Server and tool code. Tests, their helpers and empty files have nothing to prove."""
    helper = Path(path).name == "helpers.py" and "tests" in Path(path).parts
    return not (repo.is_test(path) or helper or not (root / path).read_text().strip())


def check_tests(context: Context) -> Result:
    """Tests pass and run enough of each folder."""
    policy = repo.load_policy(context.root)
    paths = _python(context.root)
    code = [p for p in paths if _counted(context.root, p)] + native.sources(context.root)
    if not code:
        return Result("tests and coverage", not_applicable="no code yet")
    with tempfile.TemporaryDirectory() as scratch:
        status, output, measured = _measure(context.root, Path(scratch))
    if status == NO_TESTS:
        finding = Finding("TOL-2", "tests", "no test ran, but there is code", "add tests")
        return Result("tests and coverage", (finding,))
    findings, seen = _by_folder(policy, code, measured)
    if status:
        findings.insert(0, Finding("CON-10", "tests", f"tests failed\n{output}", "fix the code"))
    return Result("tests and coverage", tuple(findings), ", ".join(seen))

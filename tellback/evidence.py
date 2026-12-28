"""Compare individual test executions against the two sides of a Git diff."""

import ast
import hashlib
import json
import os
import re
import sys
import time
from inspect import CO_OPTIMIZED
from pathlib import Path
from types import CodeType

from tellback.data import Data
from tellback.live import Live
from tellback.reader import git

OF_TESTS = re.compile(r"^(test_.*|.*_test|conftest)\.py$")
"""The names of files that hold tests, or what tests need."""


def collect(live: Live, extra: Path | None = None) -> Data:
    """Use each configured runner once. Never treat a partial run as a clean suite."""
    groups: list[Data] = []
    seen: set[int] = set()
    for suffix, lang in live.languages().items():
        if id(lang) in seen or (extra and extra.suffix not in lang["files"]):
            continue
        seen.add(id(lang))
        suite = [str(extra)] if extra else lang.get("suite", [])
        if not suite or not lang.get("reach"):
            groups.append({"suite": [], "complete": False, "runs": []})
            continue
        runs = live.reach(suite, suffix=suffix)
        groups.append(
            {
                "suite": [extra.name] if extra else suite,
                "complete": bool(runs) and not live.reach_error,
                "runs": runs,
            }
        )
    return {
        "complete": bool(groups) and all(g["complete"] for g in groups),
        "suite": [x for g in groups for x in g["suite"]],
        "runs": [x for g in groups for x in g["runs"]],
    }


def key(parts: list[str]) -> str:
    """One name for all that is known to decide a suite's result, also what the tests inherit."""
    own = sorted(Path(__file__).parent.rglob("*.py"))
    code = [hashlib.sha256(f.read_bytes()).hexdigest() for f in own]
    places = [Path(p) for p in sys.path if p]
    there = sorted({d.name for place in places for d in place.glob("*.dist-info")})
    around = [f"{name}={value}" for name, value in sorted(os.environ.items())]
    whole = "\0".join([*parts, sys.version, *code, *there, *around])
    return hashlib.sha256(whole.encode()).hexdigest()[:24]


def remember(file: Path, batch: Data) -> None:
    """Keep a suite that finished with nothing failed. Anything else is run again next time."""
    if batch["complete"] and all(r["result"] != "failed" for r in batch["runs"]):
        file.parent.mkdir(parents=True, exist_ok=True)
        draft = file.with_suffix(f".{os.getpid()}")
        draft.write_text(json.dumps({**batch, "when": time.strftime("%d %b, %H:%M")}), "utf-8")
        draft.chmod(0o600)
        draft.replace(file)


def recall(file: Path) -> Data | None:
    """What was kept, or nothing."""
    return json.loads(file.read_text("utf-8")) if file.is_file() else None


def hunks(root: Path, base: str, files: list[Data]) -> tuple[Data, Data]:
    """Deleted and inserted line numbers, including edits to a test itself."""
    sides: tuple[Data, Data] = ({}, {})
    for file in files:
        path = file["file"]
        diff = git(
            root, "diff", "--no-color", "--no-ext-diff", "--no-renames", "-U0", base, "--", path
        )
        for match in re.finditer(
            r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", diff, re.MULTILINE
        ):
            for side, offset in zip(sides, (1, 3), strict=True):
                start = int(match[offset])
                count = int(match[offset + 1] or 1)
                if count:
                    side.setdefault(path, set()).update(range(start, start + count))
        if not diff and file["more"]:
            sides[1][path] = set(range(1, file["more"] + 1))
    return sides


def compact(numbers: list[int]) -> str:
    """Short inclusive ranges for display."""
    spans: list[str] = []
    while numbers:
        i = 1
        while i < len(numbers) and numbers[i] == numbers[i - 1] + 1:
            i += 1
        spans.append(str(numbers[0]) if i == 1 else f"{numbers[0]}-{numbers[i - 1]}")
        numbers = numbers[i:]
    return ", ".join(spans)


def summary(batch: Data, changed: Data) -> Data:
    """Only publish identifiers, results, times and line references. Keep repeats."""
    cases: list[Data] = []
    for run in batch["runs"]:
        hits: list[list[object]] = []
        for source in ("ran", "elsewhere"):
            for path, ranges in run.get(source, {}).items():
                if path not in changed:
                    continue
                lines = sorted(
                    n
                    for a, b in zip(ranges[::2], ranges[1::2], strict=True)
                    for n in range(a, b + 1)
                    if n in changed[path]
                )
                if lines:
                    hits.append([path, compact(lines), source == "elsewhere"])
        name = run["test"]
        cases.append(
            {
                "id": name,
                "tags": run.get("tags", []),
                "status": run["result"],
                "seconds": run["took"],
                "hits": hits,
                "edited": name.split("::")[0] in changed,
            }
        )
    kept: Data = {k: batch[k] for k in ("complete", "suite")}
    return {"cases": cases, **kept, "unsteady": batch.get("unsteady", [])}


def inside_functions(code: CodeType) -> set[int]:
    """The lines that only run when a function is called."""
    out: set[int] = set()
    for inner in (c for c in code.co_consts if isinstance(c, CodeType)):
        out |= inside_functions(inner)
        # From Python 3.14 a signature's types are a function of their own, which only a tool calls.
        if inner.co_flags & CO_OPTIMIZED and inner.co_name != "__annotate__":
            out |= {n for _, _, n in inner.co_lines() if n and n != inner.co_firstlineno}
    return out


def ran_lines(batch: Data, path: str) -> set[int]:
    """Every line of one file that any test of a suite ran."""
    out: set[int] = set()
    for run in batch["runs"]:
        for source in ("ran", "elsewhere"):
            ranges = run.get(source, {}).get(path, [])
            for a, b in zip(ranges[::2], ranges[1::2], strict=True):
                out.update(range(a, b + 1))
    return out


def unrun(root: Path, added: Data, batch: Data) -> Data:
    """Changed lines inside a function that no test ran, for each file of code.

    A file of tests isn't asked, and neither is one that can't be read as Python.
    """
    out: Data = {}
    for path, lines in sorted(added.items()):
        file = root / path
        if not path.endswith(".py") or not file.is_file() or OF_TESTS.search(file.name):
            continue
        try:
            code = compile(file.read_bytes(), path, "exec")
        except (SyntaxError, ValueError):
            continue
        if missed := sorted((lines & inside_functions(code)) - ran_lines(batch, path)):
            out[path] = compact(missed)
    return out


def edited_cases(old: Path, new: Path, files: list[Data]) -> list[str]:
    """Match Python case definitions including decorators across the two trees."""

    def definitions(path: Path) -> dict[str, str]:
        if not path.is_file():
            return {}
        try:
            tree = ast.parse(path.read_bytes())
        except (SyntaxError, ValueError):
            return {}
        found: dict[str, str] = {}

        def visit(scope: ast.Module | ast.ClassDef, prefix: str) -> None:
            for node in scope.body:
                if isinstance(node, ast.ClassDef):
                    visit(node, prefix + node.name + "::")
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    found[prefix + node.name] = ast.dump(node)

        visit(tree, "")
        return found

    changed: list[str] = []
    for entry in files:
        name = entry["file"]
        if name.endswith(".py"):
            before, after = definitions(old / name), definitions(new / name)
            changed.extend(
                name + "::" + key
                for key in before.keys() & after.keys()
                if before[key] != after[key]
            )
    return sorted(changed)

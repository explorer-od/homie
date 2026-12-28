"""Compare individual test executions against the two sides of a Git diff."""

import ast
import re
from pathlib import Path

from tellback.data import Data
from tellback.live import Live
from tellback.reader import git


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
    return {"cases": cases, "complete": batch["complete"], "suite": batch["suite"]}


def unrun(root: Path, added: Data, batch: Data) -> Data:
    """Changed lines inside a function that no test ran, for each file of code."""
    raise NotImplementedError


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

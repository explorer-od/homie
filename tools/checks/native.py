"""Rules for C files: what they include, what would hide them, and what the tests ran."""

import json
import re
import subprocess
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from tools.checks import repo
from tools.checks.result import Context, Finding, Result
from tools.checks.runner import ToolMissingError

COMPILER = "gcc"
READER = "gcov"
MAX_FILE, MAX_FUNCTION = 400, 60
# A folder is linked with only what it may use, so a call to any other folder is not found.
STRICT = [
    *("-std=c17", "-shared", "-fPIC", "-I.", "-Wl,-z,defs", "-Werror", "-Wall", "-Wextra"),
    *("-Wshadow", "-Wvla", "-Wstrict-prototypes", "-Wmissing-prototypes"),
]
SKIPPED = re.compile(r"//[^\n]*|/\*.*?\*/|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'", re.DOTALL)
INCLUDE = re.compile(r"^\s*#\s*include\b(.*)$")
DIRECTIVE = re.compile(r"^\s*#\s*(?!(?:include|define)\b|pragma\s+once\s*$)\S")
# What only works on one computer, or takes code out of the count or away from the compiler.
HIDES = re.compile(r"%:|\?\?|\b(?:_Pragma|asm|__asm|__asm__|__attribute__)\b")
UNCOUNTED = re.compile(r"\b[GL]COV_EXCL")
NAME = re.compile(r"(\w+)\s*\([^;{}]*\)\s*$")


def _plain(source: str, *, texts: bool) -> str:
    """The code without comments, and without what stands inside texts unless asked for."""

    def blank(found: re.Match[str]) -> str:
        part = found[0]
        if part.startswith("/"):
            return " " + "\n" * part.count("\n")
        return part if texts else part[0] * 2

    return SKIPPED.sub(blank, source)


def _joined(source: str) -> str:
    """Lines that end in a backslash are one line for the compiler. The count of lines stays."""
    lines = source.split("\n")
    for at in range(len(lines) - 2, -1, -1):
        if lines[at].rstrip().endswith("\\"):
            lines[at] = lines[at].rstrip()[:-1] + lines[at + 1]
            lines[at + 1] = ""
    return "\n".join(lines)


def _files(root: Path) -> list[str]:
    return [p for p in repo.files(root) if p.endswith((".c", ".h")) and not p.startswith("docs/")]


def _functions(source: str) -> Iterator[tuple[str, int, int]]:
    """Each function with code: its name, first line and last line."""
    code = _plain(source, texts=False)
    depth = start = 0
    head, name = 0, ""
    for at, sign in enumerate(code):
        if sign == "{":
            if depth == 0 and (found := NAME.search(code[head:at])):
                name, start = found[1], code.count("\n", 0, head + found.start()) + 1
            depth += 1
        elif sign == "}":
            depth -= 1
            if depth == 0 and name:
                yield name, start, code.count("\n", 0, at) + 1
                name = ""
        if depth == 0 and sign in ";}":
            head = at + 1


def sources(root: Path) -> list[str]:
    """Every C file that holds code of its own."""
    files = (p for p in _files(root) if p.endswith(".c"))
    return [p for p in files if any(_functions((root / p).read_text()))]


def _target(policy: repo.Policy, wanted: str, known: set[str]) -> str | None:
    """The folder that an include names, nothing for the system, or None if it can't be told."""
    if found := re.fullmatch(r"<([^<>]+)>", wanted):
        top = found[1].split("/")[0]
        mine = any(folder.split("/")[0] == top for folder in policy.folders)
        return (policy.owner(found[1]) or None) if mine else ""
    found = re.fullmatch(r'"([^"]+)"', wanted)
    return policy.owner(found[1]) if found and found[1] in known else None


def includes(policy: repo.Policy, root: Path, path: str, owner: str) -> list[Finding]:
    """A C file uses only what its folder's SPEC.md lists."""
    known = set(repo.files(root))
    found: list[Finding] = []
    code = _plain(_joined((root / path).read_text()), texts=True)
    for number, line in enumerate(code.splitlines(), 1):
        if not (match := INCLUDE.match(line)):
            continue
        where, target = f"{path}:{number}", _target(policy, match[1].strip(), known)
        if target is None:
            fix = "write the whole path from the top of the repository, in quotes"
            found.append(Finding("CON-11", where, "includes something that can't be followed", fix))
        elif target and target != owner and target not in policy.folders[owner].may_use:
            fix = "change both SPEC.md files and the map in an approved spec, or remove the use"
            found.append(Finding("CON-11", where, f"{owner} may not use {target}", fix))
    return found


def _hidden(path: str, source: str) -> list[Finding]:
    """Everything that would take code away from the other checks."""
    whole = _joined(source)
    code = _plain(whole, texts=False).split("\n")
    found: list[Finding] = []
    for number, (raw, line) in enumerate(zip(whole.split("\n"), code, strict=True), 1):
        outside = path.endswith(".c") and re.search(r"\bextern\b", line)
        if DIRECTIVE.search(line) or HIDES.search(line) or UNCOUNTED.search(raw) or outside:
            fix = "remove it: every patch and every check must see the same code"
            found.append(Finding("CON-10", f"{path}:{number}", "hides code from the checks", fix))
    return found


def _size(path: str, source: str) -> list[Finding]:
    found: list[Finding] = []
    length = len(source.splitlines())
    if length > MAX_FILE:
        problem = f"{length} lines, over {MAX_FILE}"
        found.append(Finding("HOW-tidy", path, problem, "split it by job"))
    for name, first, last in _functions(source):
        size = last - first + 1
        if size > MAX_FUNCTION:
            problem = f"{name} is {size} lines, over {MAX_FUNCTION}"
            found.append(Finding("HOW-tidy", path, problem, "split the function"))
        if path.endswith(".h"):
            problem = f"{name} is code in a header"
            found.append(Finding("HOW-proof", path, problem, "move it into a .c file"))
    return found


def _run(root: Path, command: list[str]) -> "subprocess.CompletedProcess[str]":
    try:
        return subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)
    except FileNotFoundError as error:
        raise ToolMissingError(command[0]) from error


def _reach(policy: repo.Policy, folder: str) -> set[str]:
    """The folder with everything it may use, and what those may use."""
    reached: set[str] = set()
    waiting = [folder]
    while waiting:
        if (name := waiting.pop()) not in reached:
            reached.add(name)
            waiting += policy.folders[name].may_use
    return reached


def _builds(policy: repo.Policy, root: Path, paths: list[str]) -> list[Finding]:
    folders = {path: policy.owner(path) for path in paths if path.endswith(".c")}
    found: list[Finding] = []
    for folder in sorted({f for f in folders.values() if f}):
        reached = _reach(policy, folder)
        used = [path for path, owner in folders.items() if owner in reached]
        with tempfile.TemporaryDirectory() as scratch:
            done = _run(root, [COMPILER, *STRICT, "-o", f"{scratch}/made.so", *used])
        if done.returncode:
            problem = f"does not build\n{done.stderr.strip()[:2000]}"
            fix = "repair what the compiler lists, or ask for the folder it needs"
            found.append(Finding("HOW-tidy", folder, problem, fix))
    return found


def _add(total: dict[int, tuple[int, list[int]]], line: dict[str, Any]) -> None:
    """Add one run of a line to what other builds of the same file ran of it."""
    branches = [int(branch["count"]) for branch in line["branches"]]
    count, before = total.get(line["line_number"], (0, [0] * len(branches)))
    both = [a + b for a, b in zip(before, branches, strict=True)]
    total[line["line_number"]] = count + int(line["count"]), both


def measure(root: Path, out: Path) -> dict[str, Any]:
    """What the tests ran of each C file, in the shape that coverage.py uses."""
    totals: dict[str, dict[int, tuple[int, list[int]]]] = {}
    for notes in sorted(out.rglob("*.gcno")):
        flags = ["--json-format", "--stdout", "--branch-probabilities"]
        done = _run(root, [READER, *flags, str(notes)])
        if done.returncode:
            raise ToolMissingError(f"{READER}: {done.stderr.strip()[:200]}")
        for made in done.stdout.splitlines():
            for file in json.loads(made)["files"]:
                total = totals.setdefault(file["file"], {})
                for line in file["lines"]:
                    _add(total, line)
    return {path: {"summary": _summary(lines)} for path, lines in totals.items()}


def _summary(lines: dict[int, tuple[int, list[int]]]) -> dict[str, int]:
    branches = [count for _, taken in lines.values() for count in taken]
    return {
        "num_statements": len(lines),
        "covered_lines": sum(count > 0 for count, _ in lines.values()),
        "num_branches": len(branches),
        "covered_branches": sum(count > 0 for count in branches),
    }


def check_native(context: Context) -> Result:
    """C files are small, hide nothing and build from what their folder may use."""
    root, paths = context.root, _files(context.root)
    if not paths:
        return Result("C files", not_applicable="no C files")
    findings: list[Finding] = []
    for path in paths:
        source = (root / path).read_text()
        findings += _hidden(path, source) + _size(path, source)
    findings += _builds(repo.load_policy(root), root, paths)
    return Result("C files", tuple(findings), f"{len(paths)} files")

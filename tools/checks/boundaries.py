"""A folder uses only what its SPEC.md lists."""

import ast
import posixpath
import re
from pathlib import Path

from tools.checks import native, repo
from tools.checks.result import Context, Finding, Result

RULE = "CON-11"
# Every way a script in a page has to load or build other code. The words are refused wherever they
# stand, also in a text or a comment: refusing too much is safe, and missing one is not.
LOADS = re.compile(r"\b(import|export|require|importScripts|eval|Function|\w*Worker|script)\b")
ADD = "change both SPEC.md files and the map in an approved spec, or remove the use"


def _finding(where: str, problem: str, fix: str = ADD) -> Finding:
    return Finding(RULE, where, problem, fix)


def _modules(tree: ast.AST, path: str) -> list[tuple[int, str]]:
    package = path.split("/")[:-1]
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [(node.lineno, name.name) for name in node.names]
        elif isinstance(node, ast.ImportFrom):
            up = package[: len(package) - node.level + 1] if node.level else []
            module = ".".join([*up, *([node.module] if node.module else [])])
            found += [(node.lineno, f"{module}.{n.name}".strip(".")) for n in node.names]
    return found


def _target(policy: repo.Policy, module: str) -> str | None:
    parts = module.split(".")
    for end in range(len(parts), 0, -1):
        candidate = "/".join(parts[:end])
        if candidate in policy.folders:
            return candidate
    return None


def _imports(policy: repo.Policy, root: Path, path: str, owner: str) -> list[Finding]:
    try:
        tree = ast.parse((root / path).read_text())
    except (SyntaxError, UnicodeDecodeError):
        return [_finding(path, "cannot be read as Python", "repair the file")]
    found: list[Finding] = []
    for line, module in _modules(tree, path):
        where = f"{path}:{line}"
        target = _target(policy, module)
        if target and target != owner and target not in policy.folders[owner].may_use:
            found.append(_finding(where, f"{owner} may not use {target}"))
        if module.split(".")[0] == "importlib" and owner != "tools":
            found.append(_finding(where, "loads code by name, which hides what is used"))
    return found


def _script(root: Path, path: str) -> list[Finding]:
    """A script stands alone, so it needs no list of what it may use."""
    fix = "put what it needs in the file itself, or use another word"
    lines = enumerate((root / path).read_text().splitlines(), 1)
    return [
        _finding(f"{path}:{number}", f"“{word[0]}” can load other code", fix)
        for number, line in lines
        if (word := LOADS.search(line))
    ]


def _source_files(policy: repo.Policy, root: Path) -> list[Finding]:
    found: list[Finding] = []
    for path in repo.files(root):
        suffix = Path(path).suffix
        if suffix not in repo.SOURCE or path.startswith("docs/"):
            continue
        owner = policy.owner(path)
        if owner is None:
            found.append(_finding(path, "belongs to no mapped folder", "move it into one"))
        elif suffix == ".js":
            found += _script(root, path)
        elif suffix in {".c", ".h"}:
            found += native.includes(policy, root, path, owner)
        elif suffix != ".py":
            fix = "add a checker for this language in tools/ first"
            found.append(_finding(path, f"there is no boundary checker for {suffix}", fix))
        else:
            found += _imports(policy, root, path, owner)
    return found


def _declared(text: str, folder: str) -> set[str] | None:
    line = re.search(r"^- \*\*May use:\*\* (.*)$", text, re.MULTILINE)
    if not line:
        return None
    links = re.findall(r"\]\(([^)]+)/SPEC\.md\)", line[1])
    return {posixpath.normpath(posixpath.join(folder, link)) for link in links}


def _specs(policy: repo.Policy, root: Path) -> list[Finding]:
    found: list[Finding] = []
    mapped = {p[: -len("/SPEC.md")] for p in repo.files(root) if p.endswith("/SPEC.md")}
    unmapped = sorted(mapped - set(policy.folders))
    found.extend(_finding(f, f"{f} has a SPEC.md but is not in the map") for f in unmapped)
    for folder, entry in policy.folders.items():
        path = root / folder / "SPEC.md"
        if not path.is_file():
            found.append(_finding(folder, "is in the map but has no SPEC.md"))
        elif _declared(path.read_text(), folder) != set(entry.may_use):
            found.append(_finding(f"{folder}/SPEC.md", "May use differs from the map"))
    return found


def _loops(policy: repo.Policy) -> list[Finding]:
    done: set[str] = set()

    def visit(folder: str, path: list[str]) -> list[Finding]:
        if folder in path:
            loop = " -> ".join([*path[path.index(folder) :], folder])
            return [_finding(folder, f"loop: {loop}", "remove one of these uses")]
        if folder in done or folder not in policy.folders:
            return []
        for target in policy.folders[folder].may_use:
            if found := visit(target, [*path, folder]):
                return found
        done.add(folder)
        return []

    for folder in policy.folders:
        if found := visit(folder, []):
            return found
    return []


def check_boundaries(context: Context) -> Result:
    """Folders use only what their rule files allow."""
    policy = repo.load_policy(context.root)
    findings = [*_specs(policy, context.root), *_loops(policy)]
    findings += _source_files(policy, context.root)
    return Result("boundaries", tuple(findings), f"{len(policy.folders)} folders")

"""Scope of a change, keys, recordings and packages."""

import ast
import re
import sys
import tomllib
from fnmatch import fnmatch
from pathlib import Path

from tools.checks import repo
from tools.checks.result import Context, Finding, Result

PROTECTED = (
    "tools/",
    ".github/",
    "check",
    "pyproject.toml",
    "uv.lock",
    ".gitignore",
    "CONSTITUTION.md",
    "AGENTS.md",
)
FREE = ("specs/", "docs/")
# A folder's own rule files are not product code, so they may travel with the checks.
RULE_FILES = ("/SPEC.md", "/AGENTS.md")
KEYS = re.compile(
    r"BEGIN [A-Z ]*PRIVATE KEY|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_\w{30,}"
    r"|\bAKIA[0-9A-Z]{16}|\bsk-[A-Za-z0-9_-]{32,}|\bAIza[0-9A-Za-z_-]{35}"
)
# Files that hold secrets by their name, whatever is inside. ".env.example" is the one to commit.
SECRET_NAMES = ("*.env", ".env.*", "master_key", "*.key")
EXAMPLE = ".env.example"
SOUND = {".wav", ".mp3", ".m4a", ".ogg", ".opus", ".flac", ".aac"}


def _spec(root: Path, number: str) -> tuple[str, str, list[str]] | None:
    for path in root.glob(f"specs/{number}-*/spec.md"):
        head = path.read_text().split("---")[1]
        status = re.search(r"^status: *(\w+)", head, re.MULTILINE)
        folders = re.search(r"^folders: *\[(.*)\]", head, re.MULTILINE)
        listed = [f.strip() for f in folders[1].split(",")] if folders else []
        return path.parent.relative_to(root).as_posix(), status[1] if status else "", listed
    return None


def check_scope(context: Context) -> Result:
    """A change stays inside the folders its spec lists."""
    if not context.base:
        return Result("scope", not_applicable="no base revision given (--base)")
    root = context.root
    branch = repo.branch(root)
    number = repo.task_of(branch).partition("/")[0]
    spec = _spec(root, number) if number else None
    if not spec:
        finding = Finding("CON-9", branch, "no spec for this branch", "name it NNN/TNN-short-name")
        return Result("scope", (finding,))
    folder, status, listed = spec
    findings: list[Finding] = []
    if status != "approved":
        problem = f"spec {number} is not approved"
        findings.append(Finding("CON-9", folder, problem, "ask the owner to approve it"))
    changed = repo.git(root, "diff", "--name-only", "--no-renames", context.base).split()
    allowed = tuple(f"{f}/" for f in [*listed, folder])
    for path in changed:
        if path not in listed and not path.startswith(allowed):
            problem = f"outside the folders of spec {number}"
            findings.append(Finding("CON-9", path, problem, "remove it or write a spec for it"))
    others = [p for p in changed if not p.startswith((*PROTECTED, *FREE))]
    others = [p for p in others if not p.endswith(RULE_FILES)]
    if others and any(p.startswith(PROTECTED) for p in changed):
        problem = "checks and product code changed together"
        fix = "change tools/, .github/ and rules in a change of its own"
        findings.append(Finding("CON-10", branch, problem, fix))
    return Result("scope", tuple(findings), f"{len(changed)} files against spec {number}")


def _secrets(root: Path, paths: list[str]) -> list[Finding]:
    found: list[Finding] = []
    for path in paths:
        if Path(path).suffix.lower() in SOUND:
            fix = "keep recordings outside the repo"
            found.append(Finding("CON-13", path, "is a sound recording", fix))
            continue
        name = Path(path).name
        if name != EXAMPLE and any(fnmatch(name, pattern) for pattern in SECRET_NAMES):
            fix = "remove it, keep secrets outside the repo, and revoke what it held"
            found.append(Finding("CON-13", path, "is a secret file", fix))
            continue
        text = (root / path).read_text(errors="ignore")
        for number, line in enumerate(text.splitlines(), 1):
            if KEYS.search(line):
                fix = "remove it, then revoke the key: it stays in history"
                found.append(Finding("CON-13", f"{path}:{number}", "looks like a key", fix))
    return found


# Packages that share one import name. Only these dotted names count as the package,
# so declaring one never lets the others under the same name in.
PROVIDED = {"google.adk": "google_adk", "google.genai": "google_genai"}


def _package(module: str) -> str:
    """The declared package that an imported module comes from."""
    for prefix, package in PROVIDED.items():
        if module == prefix or module.startswith(f"{prefix}."):
            return package
    return module.split(".", maxsplit=1)[0].lower()


def _packages(root: Path, paths: list[str]) -> list[Finding]:
    project = tomllib.loads((root / "pyproject.toml").read_text())
    groups: dict[str, list[str]] = project.get("dependency-groups", {})
    wanted: list[str] = list(project["project"]["dependencies"])
    wanted += [dep for group in groups.values() for dep in group]
    found: list[Finding] = []
    for dep in wanted:
        if not re.fullmatch(r"[\w.\-]+(\[[\w,\-]+\])?==[\w.]+", dep):
            problem = f"{dep} is not an exact version"
            found.append(Finding("CON-15", "pyproject.toml", problem, "pin it with =="))
    if not (root / "uv.lock").is_file():
        found.append(Finding("CON-15", "uv.lock", "uv.lock is missing", "run `uv lock`"))
    declared = {re.split(r"[\[=<>~!]", d)[0].lower().replace("-", "_") for d in wanted}
    local = {p.split("/")[0].removesuffix(".py") for p in paths if p.endswith(".py")}
    for path in (p for p in paths if p.endswith(".py") and not p.startswith("docs/")):
        known = sys.stdlib_module_names | local
        imported = _imported(root / path)
        unlisted = {m for m in imported if _package(m) not in declared}
        for name in sorted({m.split(".", maxsplit=1)[0] for m in unlisted}):
            if name not in known:
                problem = f"imports {name}, which is not a declared package"
                found.append(Finding("CON-15", path, problem, "ask before adding a package"))
    return found


def _imported(path: Path) -> set[str]:
    try:
        tree = ast.parse(path.read_text())
    except SyntaxError:
        return set()
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {n.name for n in node.names}
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
            names |= {f"{node.module}.{n.name}" for n in node.names}
        elif isinstance(node, ast.Call) and (named := _by_name(node)):
            names.add(named)
    return names


def _by_name(call: ast.Call) -> str:
    """The module a call imports by a written name, or nothing."""
    target = call.func
    called = target.id if isinstance(target, ast.Name) else getattr(target, "attr", "")
    if called not in {"__import__", "import_module"} or not call.args:
        return ""
    first = call.args[0]
    if not isinstance(first, ast.Constant) or not isinstance(first.value, str):
        return ""
    return "" if first.value.startswith(".") else first.value


def check_security(context: Context) -> Result:
    """No keys or unlisted packages get in."""
    paths = repo.files(context.root)
    findings = _secrets(context.root, paths) + _packages(context.root, paths)
    return Result("keys and packages", tuple(findings), f"{len(paths)} files")

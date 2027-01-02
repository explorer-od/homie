"""Test-first is proved from the commits, and tests are never weakened."""

import io
import re
import tempfile
import tokenize
import xml.etree.ElementTree as ET
from pathlib import Path

from tools.checks import planned, quality, repo
from tools.checks.repo import GitError
from tools.checks.result import Context, Finding, Result

__all__ = ["GitError", "check_red", "check_weakened"]

IGNORES = re.compile(r"#.*\b(noqa|type:\s*ignore|pyright:\s*ignore|pragma:\s*no cover)")
SKIPS = re.compile(r"mark \. (skip|skipif|xfail)\b|pytest \. (skip|xfail|importorskip)\b")
NOT_REAL = re.compile(r"ImportError|ModuleNotFoundError|SyntaxError")


def _at(root: Path, rev: str, path: str) -> str:
    try:
        return repo.git(root, "show", f"{rev}:{path}")
    except GitError:
        return ""


def _changed(root: Path, older: str, newer: str) -> list[str]:
    names = repo.git(root, "diff", "--name-only", "--no-renames", older, newer)
    return names.split()


def _own_changes(root: Path, sha: str) -> list[str]:
    """The files a commit changed itself: for a merge, those unlike every parent."""
    parents = repo.git(root, "rev-list", "--parents", "-n", "1", sha).split()[1:]
    if len(parents) > 1:
        return repo.git(root, "diff-tree", "-r", "-c", "--no-commit-id", "--name-only", sha).split()
    return _changed(root, f"{sha}^", sha)


def _red_tests(root: Path, commits: list[str]) -> dict[tuple[str, str], str]:
    """(file, test) -> the last red: commit that wrote it."""
    latest: dict[tuple[str, str], str] = {}
    for sha in commits:
        for path in filter(repo.is_test, _changed(root, f"{sha}^", sha)):
            before = repo.test_functions(_at(root, f"{sha}^", path))
            for name, tree in repo.test_functions(_at(root, sha, path)).items():
                if before.get(name) != tree:
                    latest[path, name] = sha
    return latest


def _outcomes(worktree: Path, ids: list[str]) -> dict[str, str]:
    report = worktree / "red.xml"
    quality_run = ["pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={report}", *ids]
    quality.run_module(worktree, *quality_run)
    outcomes: dict[str, str] = {}
    if not report.exists():
        return outcomes
    for case in ET.parse(report).iter("testcase"):
        name = case.get("name", "").split("[")[0]
        bad = [c for c in case if c.tag in {"failure", "error"}]
        real = bad and not NOT_REAL.search(bad[0].get("message", ""))
        state = "red" if real else "unloadable" if bad else "passed"
        if outcomes.get(name) != "passed":
            outcomes[name] = state
    return outcomes


def _replay(root: Path, sha: str, tests: list[tuple[str, str]]) -> list[Finding]:
    with tempfile.TemporaryDirectory() as scratch:
        tree = Path(scratch) / "tree"
        repo.git(root, "worktree", "add", "-q", "--detach", str(tree), sha)
        try:
            outcomes = _outcomes(tree, [f"{path}::{name}" for path, name in tests])
        finally:
            repo.git(root, "worktree", "remove", "--force", str(tree))
    found: list[Finding] = []
    for path, name in tests:
        state = outcomes.get(name.split("::")[-1], "unloadable")
        if state == "passed":
            problem = f"{name} passed before the code existed"
            found.append(Finding("CON-10", path, problem, "make the test demand the behaviour"))
        elif state == "unloadable":
            problem = f"{name} could not be loaded at its red: commit"
            found.append(Finding("CON-10", path, problem, "add empty stubs in the red: commit"))
    return found


def check_red(context: Context) -> Result:
    """Each red commit was seen to fail."""
    if not context.base:
        return Result("test-first", not_applicable="no base revision given (--base)")
    root = context.root
    log = repo.git(root, "log", "--reverse", "--format=%H %s", f"{context.base}..HEAD")
    commits = [line.split(" ", 1) for line in log.splitlines()]
    reds = [sha for sha, subject in commits if subject.startswith("red:")]
    findings: list[Finding] = []
    behaviour = [
        path
        for sha, subject in commits
        if not subject.startswith(("red:", "tidy:", "docs:"))
        for path in _own_changes(root, sha)
        if path.endswith((".py", ".c", ".h")) and not repo.is_test(path)
    ]
    if behaviour and not reds:
        problem = "code changed but there is no red: commit"
        findings.append(Finding("CON-10", behaviour[0], problem, "commit the failing test first"))
    by_commit: dict[str, list[tuple[str, str]]] = {}
    for (path, name), sha in _red_tests(root, reds).items():
        by_commit.setdefault(sha, []).append((path, name))
        now = repo.test_functions(_at(root, "HEAD", path))
        if now.get(name) != repo.test_functions(_at(root, sha, path))[name]:
            problem = f"{name} changed after its red: commit"
            findings.append(Finding("CON-10", path, problem, "stop and ask for a review"))
    for sha, tests in by_commit.items():
        findings += _replay(root, sha, tests)
    return Result("test-first", tuple(findings), f"{len(reds)} red: commits")


def _switches(source: str) -> int:
    """Count ignore comments and skips, without counting words inside strings."""
    count = 0
    code: list[str] = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.COMMENT:
                count += bool(IGNORES.search(token.string))
            elif token.type != tokenize.STRING:
                code.append(token.string)
    except (tokenize.TokenError, SyntaxError):
        return count + len(IGNORES.findall(source))
    return count + len(SKIPS.findall(" ".join(code)))


def _limits(root: Path, base: str) -> list[Finding]:
    before = _at(root, base, repo.MAP)
    if not before:
        return []
    old, new = repo.parse_policy(before), repo.load_policy(root)
    fix = "limits may go up, never down"
    found = [
        Finding(
            "CON-10", repo.MAP, f"{level} lines went down from {old.lines[level]} to {now}", fix
        )
        for level, now in new.lines.items()
        if (now or 0) < (old.lines.get(level) or 0)
    ]
    for name, folder in old.folders.items():
        if name not in new.folders:
            continue
        needed = old.lines[folder.level] or 0
        if (old.lines[new.folders[name].level] or 0) < needed:
            found.append(Finding("CON-10", repo.MAP, f"{name} needs less proof than before", fix))
    return found


def _was_due(root: Path, base: str, due: str) -> bool:
    folder = f"specs/{due.partition('/')[0]}-"
    paths = repo.git(root, "ls-tree", "-r", "--name-only", base, "specs/").splitlines()
    lists = [p for p in paths if p.startswith(folder) and p.endswith("/tasks.md")]
    states = planned.combine([_at(root, base, path) for path in lists])
    return planned.is_over(due.partition("/")[2], states)


def _postponed(root: Path, base: str) -> list[Finding]:
    """The list of waiting demands can only get shorter, and a due one stays due."""
    current = root / planned.LIST
    if current.is_file() and not current.read_text().strip():
        return [
            Finding("CON-10", planned.LIST, "the list file is empty", "write {} if nothing waits")
        ]
    before = _at(root, base, planned.LIST)
    if not before:
        return []
    if not current.is_file():
        fix = "keep it, empty if nothing waits"
        return [Finding("CON-10", planned.LIST, "the list was removed", fix)]
    old, new = planned.parse(before), planned.load(root)
    fix = "the list may only shrink; ask the owner"
    moved = sorted(name for name, due in new.items() if old.get(name) != due)
    found = [Finding("CON-10", planned.LIST, f"{name} now waits longer", fix) for name in moved]
    for name, due in sorted(new.items()):
        if name in moved or due == planned.LATER:
            continue
        if _was_due(root, base, due) and planned.waiting(root, name):
            fix = "a task state moved backwards; restore it"
            found.append(Finding("CON-10", planned.LIST, f"{name} waits again", fix))
    return found


def check_weakened(context: Context) -> Result:
    """No test, limit or check was loosened."""
    if not context.base:
        return Result("weakened tests", not_applicable="no base revision given (--base)")
    root, base = context.root, context.base
    repo.git(root, "rev-parse", "--verify", f"{base}^{{commit}}")
    findings = _limits(root, base) + _postponed(root, base)
    changed = repo.git(root, "diff", "--name-only", "--no-renames", base).split()
    changed = sorted({*changed, *repo.git(root, "ls-files", "-o", "--exclude-standard").split()})
    for path in (p for p in changed if p.endswith(".py")):
        before = _at(root, base, path)
        now = (root / path).read_text() if (root / path).is_file() else ""
        if repo.is_test(path) and before:
            for name in set(repo.test_functions(before)) - set(repo.test_functions(now)):
                fix = "restore it, or ask the owner to approve removing it"
                findings.append(Finding("CON-10", path, f"{name} was removed", fix))
        if _switches(now) > _switches(before):
            fix = "remove it and repair the cause"
            findings.append(Finding("CON-10", path, "switches a check off", fix))
    return Result("weakened tests", tuple(findings), f"{len(changed)} changed files")

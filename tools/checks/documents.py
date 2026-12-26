"""Specs, tests and written claims agree with each other."""

import posixpath
import re
from pathlib import Path

from tools.checks import planned, repo
from tools.checks.result import Context, Finding, Result

CLAIM = re.compile(r"\b(is safe|are safe|waterproof|fully tested|has been tested)\b", re.IGNORECASE)
DENIAL = re.compile(
    r"\b(not|no|never|nor|without|unless|whether|cannot|can't)\b|n['\u2019]t\b", re.IGNORECASE
)
LINK = re.compile(r"\]\(([^)\s]+)\)")


def _prose(path: Path) -> list[tuple[int, str]]:
    """Lines of a Markdown file with code blocks and inline code removed."""
    lines: list[tuple[int, str]] = []
    fenced = never = False
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced:
            if line.startswith("#"):
                never = line.strip("# ").lower() == "must never"
            if never:
                continue
            lines.append((number, re.sub(r"`[^`]*`", "", line)))
    return lines


def _markdown(root: Path) -> list[str]:
    return [p for p in repo.files(root) if p.endswith(".md")]


def _links(root: Path, path: str) -> list[Finding]:
    found: list[Finding] = []
    for number, line in _prose(root / path):
        for target in LINK.findall(line):
            name = target.split("#")[0]
            if not name or re.match(r"[a-z]+:", name):
                continue
            where = posixpath.normpath(posixpath.join(posixpath.dirname(path), name))
            if not (root / where).exists():
                problem = f"link to {where}, which does not exist"
                found.append(Finding("TOL-3", f"{path}:{number}", problem, "correct the link"))
    return found


def _rule_of(test: str) -> str | None:
    match = re.match(r"test_([a-z]+)(\d+)_", test.rsplit("::", maxsplit=1)[-1])
    return f"{match[1].upper()}-{match[2]}" if match else None


def _coverage_of_rules(policy: repo.Policy, root: Path) -> list[Finding]:
    paths = [p for p in repo.files(root) if p.endswith(".py")]
    known = {rule for f in policy.folders.values() for rule in f.rules}
    tested: dict[str | None, set[str]] = {}
    found: list[Finding] = []
    for path in filter(repo.is_test, paths):
        for name in repo.test_functions((root / path).read_text()):
            rule = _rule_of(name)
            if not rule:
                continue
            tested.setdefault(policy.owner(path), set()).add(rule)
            if rule not in known:
                problem = f"{name} names {rule}, which no SPEC.md defines"
                found.append(Finding("CON-10", path, problem, "use a rule that exists"))
    for rule in sorted(set(planned.load(root)) - known - {"journeys"}):
        problem = f"{rule} waits, but no SPEC.md defines it"
        found.append(Finding("CON-10", planned.LIST, problem, "remove the entry"))
    code = {policy.owner(p) for p in paths if not repo.is_test(p) and Path(p).name != "__init__.py"}
    for folder in sorted(f for f in code if f):
        for rule in policy.folders[folder].rules:
            if rule not in tested.get(folder, set()) and not planned.waiting(root, rule):
                fix = f"add test_{rule.lower().replace('-', '')}_… in {folder}"
                found.append(Finding("CON-10", folder, f"{rule} has code but no test", fix))
    return found


def check_specs(context: Context) -> Result:
    """Specs, links and rule numbers hold together."""
    root = context.root
    findings = _coverage_of_rules(repo.load_policy(root), root)
    documents = _markdown(root)
    for path in documents:
        findings += _links(root, path)
    return Result("specs and links", tuple(findings), f"{len(documents)} documents")


def check_claims(context: Context) -> Result:
    """Documents say only what was shown."""
    findings: list[Finding] = []
    documents = _markdown(context.root)
    for path in documents:
        for number, line in _prose(context.root / path):
            if CLAIM.search(line) and not DENIAL.search(line):
                fix = "say what was shown, or link the record"
                where = f"{path}:{number}"
                findings.append(Finding("CON-14", where, "claims more than was shown", fix))
    return Result("truthful wording", tuple(findings), f"{len(documents)} documents")

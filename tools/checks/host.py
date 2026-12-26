"""Workflows cannot pass without every check, and pull requests get no power."""

import json
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from tools.checks import repo
from tools.checks.result import Context, Finding, Result

PIN = re.compile(r"@[0-9a-f]{40}\b")


def _jobs(text: str) -> dict[str, str]:
    body = text.split("\njobs:\n", 1)[-1]
    parts = re.split(r"^  ([\w-]+):\n", body, flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def _safety(path: str, text: str) -> list[Finding]:
    found: list[Finding] = []

    def add(problem: str, fix: str) -> None:
        found.append(Finding("GIT-2", path, problem, fix))

    for used in re.findall(r"uses:\s*(\S+)", text):
        if not used.startswith("./") and not PIN.search(used):
            add(f"{used} is not pinned to a commit", "use the full commit id")
    if "pull_request" not in text:
        return found
    if "pull_request_target" in text:
        add("uses pull_request_target, which trusts outside code", "use pull_request")
    if "\npermissions:\n" not in f"\n{text}":
        add("has no permissions block", "add `permissions: contents: read`")
    if re.search(r"^\s+[\w-]+:\s*write\b", text, re.MULTILINE):
        add("asks for write access", "pull request jobs only read")
    if "secrets." in text:
        add("gives a pull request job a secret", "remove it")
    return found


def _gate(path: str, text: str) -> list[Finding]:
    jobs = _jobs(text)

    def bad(problem: str) -> Finding:
        return Finding("GIT-1", path, problem, "all-checks must require every job, always")

    gate = jobs.pop("all-checks", None)
    if gate is None:
        return [bad("there is no all-checks job")]
    found: list[Finding] = []
    if "if: always()" not in gate:
        found.append(bad("all-checks can be skipped"))
    needs = re.search(r"needs:\s*\[(.*)\]", gate)
    waited = {n.strip() for n in needs[1].split(",")} if needs else set[str]()
    for job in jobs:
        if job not in waited:
            found.append(bad(f"all-checks does not wait for {job}"))
        if f'needs.{job}.result }}}}" = success' not in gate:
            found.append(bad(f"all-checks does not require {job} to succeed"))
    return found


def check_workflows(context: Context) -> Result:
    """The CI files keep their safety settings."""
    root = context.root
    paths = [p for p in repo.files(root) if re.match(r"\.github/workflows/.*\.ya?ml$", p)]
    if not paths:
        finding = Finding("GIT-1", ".github/workflows", "no workflow", "add check.yml")
        return Result("workflows", (finding,))
    findings: list[Finding] = []
    for path in paths:
        text = (root / path).read_text()
        findings += _safety(path, text)
        if path.endswith("/check.yml"):
            findings += _gate(path, text)
    return Result("workflows", tuple(findings), f"{len(paths)} files")


def drift(wanted: Mapping[str, object], actual: Mapping[str, object]) -> list[str]:
    """Say where the hosted settings differ from the wanted ones."""
    return [
        f"{name}: wanted {value!r}, found {actual.get(name, 'nothing')!r}"
        for name, value in wanted.items()
        if actual.get(name) != value
    ]


def _settings(raw: str) -> dict[str, object]:
    """Reduce GitHub's branch protection answer to the settings we care about."""
    data: dict[str, Any] = json.loads(raw or "{}")
    checks: dict[str, Any] = data.get("required_status_checks") or {}
    reviews: dict[str, Any] = data.get("required_pull_request_reviews") or {}
    admins: dict[str, Any] = data.get("enforce_admins") or {}
    pushes: dict[str, Any] = data.get("allow_force_pushes") or {}
    deletions: dict[str, Any] = data.get("allow_deletions") or {}
    return {
        "required_status_checks": sorted(checks.get("contexts", [])),
        "branch_up_to_date": checks.get("strict", False),
        "enforce_admins": admins.get("enabled", False),
        "approvals": reviews.get("required_approving_review_count", 0),
        "allow_force_pushes": pushes.get("enabled", True),
        "allow_deletions": deletions.get("enabled", True),
    }


def main() -> int:
    """Nightly: compare standard input (GitHub's answer) with .github/protection.json."""
    wanted: dict[str, object] = json.loads(Path(".github/protection.json").read_text())
    differences = drift(wanted, _settings(sys.stdin.read()))
    for line in differences:
        sys.stdout.write(f"GIT-3 {line}\n")
    return 1 if differences else 0


if __name__ == "__main__":
    sys.exit(main())

"""Settings of the hosted repository."""

from pathlib import Path

import pytest

from tools.checks import host
from tools.checks.result import Context
from tools.tests.helpers import write

SHA = "a" * 40
GOOD = f"""on:
  pull_request:
  merge_group:
permissions:
  contents: read
jobs:
  checks:
    steps:
      - uses: actions/checkout@{SHA} # v1
  all-checks:
    if: always()
    needs: [checks]
    steps:
      - run: test "${{{{ needs.checks.result }}}}" = success
"""
WANTED: dict[str, object] = {"required_status_checks": ["all-checks"], "enforce_admins": True}


def problems(tmp_path: Path, workflow: str) -> str:
    write(tmp_path, {".github/workflows/check.yml": workflow})
    return "\n".join(map(str, host.check_workflows(Context(tmp_path)).findings))


def test_git1_a_good_workflow_passes(tmp_path: Path) -> None:
    assert problems(tmp_path, GOOD) == ""


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("needs: [checks]", "needs: []", "does not wait for checks"),
        ("needs.checks.result", "needs.other.result", "does not require checks to succeed"),
        ("if: always()", "if: success()", "can be skipped"),
        ("  all-checks:", "  other-checks:", "no all-checks job"),
    ],
)
def test_git1_a_weak_final_check_is_refused(
    tmp_path: Path, old: str, new: str, message: str
) -> None:
    assert message in problems(tmp_path, GOOD.replace(old, new))


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (SHA, "v4", "not pinned to a commit"),
        ("contents: read", "contents: write", "asks for write access"),
        ("  pull_request:\n", "  pull_request_target:\n", "pull_request_target"),
        (
            "    steps:\n      - uses",
            "    env: ${{ secrets.X }}\n    steps:\n      - uses",
            "secret",
        ),
        ("permissions:\n  contents: read\n", "", "no permissions block"),
    ],
)
def test_git2_unsafe_pull_request_jobs_are_refused(
    tmp_path: Path, old: str, new: str, message: str
) -> None:
    assert message in problems(tmp_path, GOOD.replace(old, new))


def test_git2_no_workflow_at_all_is_refused(tmp_path: Path) -> None:
    assert not host.check_workflows(Context(write(tmp_path, {"a.md": ""}))).passed


def test_git3_matching_settings_pass() -> None:
    assert host.drift(WANTED, dict(WANTED)) == []


@pytest.mark.parametrize("actual", [{}, {"required_status_checks": [], "enforce_admins": True}])
def test_git3_changed_or_unreadable_settings_are_reported(actual: dict[str, object]) -> None:
    assert host.drift(WANTED, actual)

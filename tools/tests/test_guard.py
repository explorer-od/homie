"""Scope and security checks."""

from pathlib import Path

import pytest

from tools.checks import guard
from tools.checks.result import Context
from tools.tests.helpers import commit, git, new_repo, two_folders

SPEC = "---\nstatus: {status}\nfolders: [gate]\n---\n"
PROJECT = '[project]\nname = "x"\nversion = "0"\ndependencies = [{deps}]\n'


def start(root: Path, status: str = "approved", branch: str = "003/T01-gate") -> str:
    rev = new_repo(root, two_folders() | {"specs/003-gate/spec.md": SPEC.format(status=status)})
    git(root, "checkout", "-qb", branch)
    return rev


def scope(root: Path, rev: str) -> str:
    return "\n".join(map(str, guard.check_scope(Context(root, rev)).findings))


def security(root: Path) -> str:
    return "\n".join(map(str, guard.check_security(Context(root)).findings))


def test_tol1_a_change_inside_the_spec_passes(tmp_path: Path) -> None:
    rev = start(tmp_path)
    commit(tmp_path, "red: x", {"gate/sum.py": "x = 1\n", "specs/003-gate/tasks.md": "t\n"})

    assert scope(tmp_path, rev) == ""


def test_tol1_a_change_outside_the_spec_is_refused(tmp_path: Path) -> None:
    rev = start(tmp_path)
    commit(tmp_path, "green: x", {"planner/plan.py": "x = 1\n"})

    assert "planner/plan.py: outside the folders of spec 003" in scope(tmp_path, rev)


def test_tol1_a_draft_spec_is_refused(tmp_path: Path) -> None:
    rev = start(tmp_path, status="draft")

    assert "spec 003 is not approved" in scope(tmp_path, rev)


@pytest.mark.parametrize("branch", ["feature/x", "009/T01-none"])
def test_tol1_a_branch_without_a_spec_is_refused(tmp_path: Path, branch: str) -> None:
    rev = start(tmp_path, branch=branch)

    assert "no spec" in scope(tmp_path, rev)


def test_tol1_checks_and_product_may_not_change_together(tmp_path: Path) -> None:
    rev = start(tmp_path)
    commit(tmp_path, "green: x", {"gate/sum.py": "x = 1\n", "tools/x.py": "y = 1\n"})

    assert "in a change of its own" in scope(tmp_path, rev)


def test_tol2_scope_without_a_base_is_not_applicable(tmp_path: Path) -> None:
    assert guard.check_scope(Context(tmp_path)).not_applicable


def clean(root: Path, deps: str = "", files: dict[str, str] | None = None) -> None:
    new_repo(root, {"pyproject.toml": PROJECT.format(deps=deps), "uv.lock": "x"} | (files or {}))


def test_tol1_a_clean_repo_passes(tmp_path: Path) -> None:
    clean(tmp_path, '"httpx==1.0"', {"gate/a.py": "import json\nimport httpx\nimport gate\n"})

    assert security(tmp_path) == ""


@pytest.mark.parametrize(
    "secret",
    ["-----BEGIN " + "PRIVATE KEY-----", "ghp_" + "a" * 36, "AKIA" + "A" * 16, "sk-" + "a" * 40],
)
def test_tol1_a_key_is_refused(tmp_path: Path, secret: str) -> None:
    clean(tmp_path, files={"a.txt": f"token={secret}\n"})

    assert "looks like a key" in security(tmp_path)


def test_tol1_recordings_are_refused(tmp_path: Path) -> None:
    clean(tmp_path, files={"a.wav": "x"})

    assert "sound recording" in security(tmp_path)


def test_tol1_a_loose_version_is_refused(tmp_path: Path) -> None:
    clean(tmp_path, '"httpx>=1"')

    assert "httpx>=1 is not an exact version" in security(tmp_path)


def test_tol1_an_undeclared_package_is_refused(tmp_path: Path) -> None:
    clean(tmp_path, files={"gate/a.py": "import requests\n"})

    assert "imports requests, which is not a declared package" in security(tmp_path)


def test_tol2_a_missing_lock_file_is_refused(tmp_path: Path) -> None:
    new_repo(tmp_path, {"pyproject.toml": PROJECT.format(deps="")})

    assert "uv.lock is missing" in security(tmp_path)


def test_tol1_a_file_named_by_the_spec_may_change(tmp_path: Path) -> None:
    spec = SPEC.format(status="approved").replace("[gate]", "[gate, check]")
    rev = new_repo(tmp_path, two_folders() | {"specs/003-gate/spec.md": spec})
    git(tmp_path, "checkout", "-qb", "003/T01-gate")
    commit(tmp_path, "red: x", {"check": "x\n", "checked": "y\n"})

    assert "check: outside" not in scope(tmp_path, rev)
    assert "checked: outside" in scope(tmp_path, rev)


def test_tol1_build_settings_count_with_the_checks_not_the_product(tmp_path: Path) -> None:
    rev = start(tmp_path)
    commit(tmp_path, "red: x", {"tools/x.py": "y = 1\n", "uv.lock": "x\n", ".gitignore": "x\n"})

    assert "in a change of its own" not in scope(tmp_path, rev)


def test_tol1_the_checked_out_branch_wins_over_the_runner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rev = start(tmp_path)
    monkeypatch.setenv("GITHUB_HEAD_REF", "009/T01-none")
    commit(tmp_path, "green: x", {"gate/sum.py": "x = 1\n"})

    assert scope(tmp_path, rev) == ""

    git(tmp_path, "checkout", "-q", "--detach")
    assert "009/T01-none: no spec" in scope(tmp_path, rev)


@pytest.mark.parametrize(
    "path", [".env", "deploy/.env", "prod.env", "master_key", "ops/master_key", "server.key"]
)
def test_tol1_a_committed_secret_file_is_refused(tmp_path: Path, path: str) -> None:
    clean(tmp_path, files={path: "anything\n"})

    assert f"{path}: is a secret file" in security(tmp_path)


@pytest.mark.parametrize("path", [".env.local", "deploy/.env.production"])
def test_tol1_a_secret_file_for_one_setting_is_refused_too(tmp_path: Path, path: str) -> None:
    clean(tmp_path, files={path: "anything\n"})

    assert f"{path}: is a secret file" in security(tmp_path)


@pytest.mark.parametrize("path", [".env.example", "docs/env.md", "gate/key.py"])
def test_tol1_an_example_or_ordinary_file_is_not_a_secret_file(tmp_path: Path, path: str) -> None:
    clean(tmp_path, files={path: "anything = 1\n"})

    assert "secret file" not in security(tmp_path)


ADK = '"google-adk==1.0", "google-genai==1.0"'
ADK_ONLY = '"google-adk==1.0"'


@pytest.mark.parametrize(
    "line",
    [
        "from google.adk.agents import LlmAgent",
        "import google.adk",
        "from google.genai import types",
        "from google import genai",
    ],
)
def test_tol1_a_declared_package_may_be_imported_by_its_own_name(tmp_path: Path, line: str) -> None:
    clean(tmp_path, ADK, {"gate/a.py": f"{line}\n"})

    assert security(tmp_path) == ""


@pytest.mark.parametrize(
    "line",
    [
        "from google.cloud import storage",
        "from google import auth",
        "import google",
        "import google.adkother",
    ],
)
def test_tol1_the_shared_google_name_does_not_let_other_packages_in(
    tmp_path: Path, line: str
) -> None:
    clean(tmp_path, ADK, {"gate/a.py": f"{line}\n"})

    assert "imports google, which is not a declared package" in security(tmp_path)


def test_tol1_google_adk_must_still_be_declared(tmp_path: Path) -> None:
    clean(tmp_path, "", {"gate/a.py": "from google.adk import agents\n"})

    assert "imports google, which is not a declared package" in security(tmp_path)


@pytest.mark.parametrize("line", ["from google.genai import types", "from google import genai"])
def test_tol1_google_genai_needs_its_own_declared_package(tmp_path: Path, line: str) -> None:
    clean(tmp_path, ADK_ONLY, {"gate/a.py": f"{line}\n"})

    assert "imports google, which is not a declared package" in security(tmp_path)


def test_tol1_folders_without_python_do_not_hide_an_undeclared_import(tmp_path: Path) -> None:
    files = {"check": "#!/bin/sh\n", "specs/readme.md": "x\n", "gate/a.py": "import check, specs\n"}
    clean(tmp_path, "", files)

    found = security(tmp_path)

    assert "imports check," in found
    assert "imports specs," in found


@pytest.mark.parametrize(
    "line",
    [
        "import importlib\nimportlib.import_module('requests')",
        "from importlib import import_module\nimport_module('requests.auth')",
        "__import__('requests')",
    ],
)
def test_tol1_an_import_by_name_is_checked_too(tmp_path: Path, line: str) -> None:
    clean(tmp_path, "", {"gate/a.py": f"{line}\n"})

    assert "imports requests, which is not a declared package" in security(tmp_path)


def test_tol1_a_package_is_matched_whatever_its_letter_case(tmp_path: Path) -> None:
    clean(tmp_path, '"Deprecated==1.0"', {"gate/a.py": "import Deprecated\n"})

    assert security(tmp_path) == ""


def test_tol1_one_undeclared_name_is_reported_once_for_a_file(tmp_path: Path) -> None:
    code = "from google.cloud import storage\nfrom google.auth import default\n"
    clean(tmp_path, "", {"gate/a.py": code})

    assert security(tmp_path).count("imports google,") == 1


@pytest.mark.parametrize(
    "line", ["__import__(name)", "__import__()", "importlib.import_module('.near', __name__)"]
)
def test_tol1_a_name_that_is_not_written_out_is_left_alone(tmp_path: Path, line: str) -> None:
    clean(tmp_path, "", {"gate/a.py": f"{line}\n"})

    assert security(tmp_path) == ""

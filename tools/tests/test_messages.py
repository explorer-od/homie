"""Every refusal, word for word: where, which rule, what is wrong and how to fix it (TOL-3)."""

from pathlib import Path

import pytest

from tools.checks import boundaries, documents, guard
from tools.checks.result import Context, Finding, Result
from tools.tests.helpers import commit, git, new_repo, policy, spec, two_folders, write

BOTH = "change both SPEC.md files and the map in an approved spec, or remove the use"
PROJECT = '[project]\nname = "x"\nversion = "0"\ndependencies = [{deps}]\n'
SPEC = "---\nstatus: {status}\nfolders: [gate]\n---\n"


def boundary(where: str, problem: str, fix: str = BOTH) -> Finding:
    return Finding("CON-11", where, problem, fix)


@pytest.mark.parametrize(
    ("files", "expected"),
    [
        (
            {"gate/a.py": "import json\nimport planner.plan\n"},
            [boundary("gate/a.py:2", "gate may not use planner")],
        ),
        (
            {"gate/a.py": "import importlib.util\n"},
            [boundary("gate/a.py:1", "loads code by name, which hides what is used")],
        ),
        (
            {"gate/a.py": "def (:\n"},
            [boundary("gate/a.py", "cannot be read as Python", "repair the file")],
        ),
        (
            {"gate/a.ts": ""},
            [
                boundary(
                    "gate/a.ts",
                    "there is no boundary checker for .ts",
                    "add a checker for this language in tools/ first",
                )
            ],
        ),
        (
            {"stray.py": "", "stray.js": "", "docs/a.py": "", "stray.txt": ""},
            [
                boundary("stray.js", "belongs to no mapped folder", "move it into one"),
                boundary("stray.py", "belongs to no mapped folder", "move it into one"),
            ],
        ),
        (
            {"extra/SPEC.md": "", "more/SPEC.md": ""},
            [
                boundary("extra", "extra has a SPEC.md but is not in the map"),
                boundary("more", "more has a SPEC.md but is not in the map"),
            ],
        ),
        (
            {"planner/SPEC.md": spec([], ["PLN-1"])},
            [boundary("planner/SPEC.md", "May use differs from the map")],
        ),
    ],
)
def test_tol3_boundary_refusals(
    tmp_path: Path, files: dict[str, str], expected: list[Finding]
) -> None:
    result = boundaries.check_boundaries(Context(write(tmp_path, two_folders() | files)))

    assert result == Result("boundaries", tuple(expected), "2 folders")


def test_tol3_a_loop_is_drawn_and_a_missing_spec_is_named(tmp_path: Path) -> None:
    folders = {
        "tools/boundaries.json": policy(
            a=("Standard", ["b"], []), b=("Standard", ["c"], []), c=("Standard", ["b"], [])
        ),
        "a/SPEC.md": spec(["b"], []),
        "b/SPEC.md": spec(["c"], []),
    }

    found = boundaries.check_boundaries(Context(write(tmp_path, folders))).findings

    assert found == (
        boundary("c", "is in the map but has no SPEC.md"),
        boundary("b", "loop: b -> c -> b", "remove one of these uses"),
    )


def test_tol3_tools_may_load_by_name(tmp_path: Path) -> None:
    files = {
        "tools/boundaries.json": policy(tools=("Standard", [], [])),
        "tools/SPEC.md": spec([], []),
        "tools/a.py": "import importlib\n",
    }

    assert boundaries.check_boundaries(Context(write(tmp_path, files))).findings == ()


def test_tol3_document_refusals(tmp_path: Path) -> None:
    page = "# Title\n\n[a](gone.md) [b](gate/SPEC.md#x) [c](https://x.invalid)\nIt is safe.\n"
    files = {
        "docs/a.md": page.replace("gate/", "../gate/"),
        "gate/a.py": "",
        "gate/test_a.py": "def test_gate9_x() -> None: ...\ndef test_plain() -> None: ...\n",
    }
    context = Context(write(tmp_path, two_folders() | files))

    unknown = "test_gate9_x names GATE-9, which no SPEC.md defines"
    assert documents.check_specs(context) == Result(
        "specs and links",
        (
            Finding("CON-10", "gate/test_a.py", unknown, "use a rule that exists"),
            Finding("CON-10", "gate", "GATE-1 has code but no test", "add test_gate1_… in gate"),
            Finding(
                "TOL-3",
                "docs/a.md:3",
                "link to docs/gone.md, which does not exist",
                "correct the link",
            ),
        ),
        "3 documents",
    )
    shown = "say what was shown, or link the record"
    assert documents.check_claims(context) == Result(
        "truthful wording",
        (Finding("CON-14", "docs/a.md:4", "claims more than was shown", shown),),
        "3 documents",
    )


def started(root: Path, branch: str, status: str = "approved") -> str:
    rev = new_repo(root, two_folders() | {"specs/003-gate/spec.md": SPEC.format(status=status)})
    git(root, "checkout", "-qb", branch)
    return rev


def test_tol3_scope_refusals(tmp_path: Path) -> None:
    rev = started(tmp_path, "003/T01-gate", "draft")
    commit(tmp_path, "green: x", {"planner/a.py": "", "tools/a.py": "", "gate/a.py": ""})

    outside = "outside the folders of spec 003"
    repair = "remove it or write a spec for it"
    assert guard.check_scope(Context(tmp_path, rev)) == Result(
        "scope",
        (
            Finding(
                "CON-9",
                "specs/003-gate",
                "spec 003 is not approved",
                "ask the owner to approve it",
            ),
            Finding("CON-9", "planner/a.py", outside, repair),
            Finding("CON-9", "tools/a.py", outside, repair),
            Finding(
                "CON-10",
                "003/T01-gate",
                "checks and product code changed together",
                "change tools/, .github/ and rules in a change of its own",
            ),
        ),
        "3 files against spec 003",
    )


def test_tol3_a_branch_without_a_spec(tmp_path: Path) -> None:
    rev = started(tmp_path, "other")

    assert guard.check_scope(Context(tmp_path, rev)) == Result(
        "scope",
        (Finding("CON-9", "other", "no spec for this branch", "name it NNN/TNN-short-name"),),
    )


def test_tol3_security_refusals(tmp_path: Path) -> None:
    files = {
        "pyproject.toml": PROJECT.format(deps='"httpx>=1", "a_b==1.0", "c-d[x,y]==2"')
        + '[dependency-groups]\ndev = ["loose"]\n',
        "gate/a.py": "import os\nimport nowhere.part\nimport httpx, a_b, c_d, loose, gate\n",
        "k.txt": "fine\nAKIA" + "A" * 16 + "\n",
        "a.WAV": "x",
    }
    write(tmp_path, files)

    assert guard.check_security(Context(tmp_path)) == Result(
        "keys and packages",
        (
            Finding("CON-13", "a.WAV", "is a sound recording", "keep recordings outside the repo"),
            Finding(
                "CON-13",
                "k.txt:2",
                "looks like a key",
                "remove it, then revoke the key: it stays in history",
            ),
            Finding(
                "CON-15", "pyproject.toml", "httpx>=1 is not an exact version", "pin it with =="
            ),
            Finding("CON-15", "pyproject.toml", "loose is not an exact version", "pin it with =="),
            Finding("CON-15", "uv.lock", "uv.lock is missing", "run `uv lock`"),
            Finding(
                "CON-15",
                "gate/a.py",
                "imports nowhere, which is not a declared package",
                "ask before adding a package",
            ),
        ),
        "4 files",
    )

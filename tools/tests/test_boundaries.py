"""Folder boundaries."""

from pathlib import Path

import pytest

from tools.checks import repo
from tools.checks.boundaries import check_boundaries
from tools.checks.result import Context
from tools.tests.helpers import policy, spec, two_folders, write


def problems(root: Path) -> str:
    return "\n".join(map(str, check_boundaries(Context(root)).findings))


def test_tol1_allowed_import_passes(tmp_path: Path) -> None:
    write(tmp_path, two_folders() | {"planner/plan.py": "from gate import decide\nimport json\n"})

    assert problems(tmp_path) == ""


@pytest.mark.parametrize(
    "line",
    [
        "import planner.plan",
        "from planner.plan import x",
        "from planner import plan",
        "from ...planner import plan",
        "def f():\n    import planner",
    ],
)
def test_tol1_the_gate_may_not_import_the_planner(tmp_path: Path, line: str) -> None:
    files = two_folders() | {"gate/inner/decide.py": line + "\n", "planner/plan.py": "x = 1\n"}

    text = problems(write(tmp_path, files))

    assert "gate/inner/decide.py" in text
    assert "gate may not use planner" in text
    assert "rule CON-11" in text


def test_tol1_loading_by_name_is_refused(tmp_path: Path) -> None:
    write(tmp_path, two_folders() | {"gate/decide.py": "import importlib\n"})

    assert "loads code by name" in problems(tmp_path)


def test_tol1_a_folder_missing_from_the_map_is_refused(tmp_path: Path) -> None:
    write(tmp_path, two_folders() | {"extra/SPEC.md": spec([], ["EXT-1"])})

    assert "extra has a SPEC.md but is not in the map" in problems(tmp_path)


def test_tol1_code_outside_every_folder_is_refused(tmp_path: Path) -> None:
    write(tmp_path, two_folders() | {"stray.py": "x = 1\n"})

    assert "belongs to no mapped folder" in problems(tmp_path)


def test_tol1_a_language_without_a_checker_is_refused(tmp_path: Path) -> None:
    write(tmp_path, two_folders() | {"gate/view.ts": "export {}\n"})

    assert "no boundary checker for .ts" in problems(tmp_path)


def test_tol1_a_spec_that_disagrees_with_the_map_is_refused(tmp_path: Path) -> None:
    write(tmp_path, two_folders() | {"planner/SPEC.md": spec([], ["PLN-1"])})

    assert "differs from the map" in problems(tmp_path)


def test_tol1_a_loop_between_folders_is_refused(tmp_path: Path) -> None:
    files = {
        "tools/boundaries.json": policy(a=("Standard", ["b"], []), b=("Standard", ["a"], [])),
        "a/SPEC.md": spec(["b"], []),
        "b/SPEC.md": spec(["a"], []),
    }

    assert "loop: a -> b -> a" in problems(write(tmp_path, files))


def test_tol1_broken_python_is_refused(tmp_path: Path) -> None:
    write(tmp_path, two_folders() | {"gate/decide.py": "def (:\n"})

    assert "cannot be read as Python" in problems(tmp_path)


def test_tol1_a_script_that_stands_alone_passes(tmp_path: Path) -> None:
    write(
        tmp_path, two_folders() | {"gate/view.js": "const importance = [1];\nshow(importance);\n"}
    )

    assert problems(tmp_path) == ""


@pytest.mark.parametrize(
    "line",
    [
        'import { plan } from "../planner/plan.js";',
        'const plan = await import("../planner/plan.js");',
        'export * from "../planner/plan.js";',
        'const plan = require("../planner/plan.js");',
        'importScripts("../planner/plan.js");',
        'new Worker("../planner/plan.js");',
        'eval("1 + 1");',
        'const add = new Function("a", "return a + 1");',
        'const more = document.createElement("script");',
    ],
)
def test_tol1_a_script_may_not_load_other_code(tmp_path: Path, line: str) -> None:
    write(tmp_path, two_folders() | {"gate/view.js": f"const a = 1;\n{line}\n"})

    text = problems(tmp_path)

    assert "gate/view.js:2" in text
    assert "can load other code" in text
    assert "rule CON-11" in text


def test_tol1_nothing_in_homie_may_use_tellback() -> None:
    folders = repo.load_policy(Path(__file__).resolve().parents[2]).folders

    assert folders["tellback"].may_use == ()
    assert [name for name, folder in folders.items() if "tellback" in folder.may_use] == []

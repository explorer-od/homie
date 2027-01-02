"""C files: what they include, what would hide them, and what the tests ran."""

from pathlib import Path

import pytest

from tools.checks import history, native, quality
from tools.checks.boundaries import check_boundaries
from tools.checks.result import Context, Finding
from tools.checks.runner import ToolMissingError
from tools.tests.helpers import commit, new_repo, policy, spec, two_folders, write

HEADER = "#pragma once\n\nint gate_add(int a, int b);\n"
CODE = '#include "gate/sum.h"\n\nint gate_add(int a, int b) {\n    return a + b;\n}\n'
LOADER = """import ctypes
import os
import subprocess
import tempfile
from pathlib import Path


def test_gate1_adds() -> None:
    out = Path(os.environ.get("NATIVE_C_OUT") or tempfile.mkdtemp())
    out.mkdir(parents=True, exist_ok=True)
    made, lib = str(out / "sum.o"), str(out / "sum.so")
    flags = ["-fPIC", "--coverage", "-I."]
    subprocess.run(["gcc", *flags, "-c", "gate/sum.c", "-o", made], check=True)
    subprocess.run(["gcc", "-shared", "--coverage", made, "-o", lib], check=True)
    assert ctypes.CDLL(lib).gate_add(1, 2) == 3
"""


def project(root: Path, **extra: str) -> Context:
    files = two_folders() | {
        "gate/__init__.py": "",
        "gate/sum.h": HEADER,
        "gate/sum.c": CODE,
        "gate/test_sum.py": LOADER,
    }
    named = {k.replace("__", "/").replace("_dot_", "."): v for k, v in extra.items()}
    return Context(write(root, files | named))


def text(findings: tuple[Finding, ...]) -> str:
    return "\n".join(map(str, findings))


def boundaries(context: Context) -> str:
    return text(check_boundaries(context).findings)


def problems(context: Context) -> str:
    return text(native.check_native(context).findings)


def test_tol1_a_c_file_may_include_its_own_folder_and_the_system(tmp_path: Path) -> None:
    more = "#include <stdint.h>\n" + CODE

    assert boundaries(project(tmp_path, gate__sum_dot_c=more)) == ""


def test_tol1_a_c_file_may_include_a_folder_that_its_rules_list(tmp_path: Path) -> None:
    assert boundaries(project(tmp_path, planner__plan_dot_c='#include "gate/sum.h"\n')) == ""


@pytest.mark.parametrize(
    "line",
    [
        '#include "planner/plan.h"',
        '  #  include   "planner/plan.h"',
        '#inc\\\nlude "planner/plan.h"',
        '#/* a */include "planner/plan.h"',
        "#include <planner/plan.h>",
    ],
)
def test_tol1_the_gate_may_not_include_the_planner(tmp_path: Path, line: str) -> None:
    context = project(tmp_path, planner__plan_dot_h="#pragma once\n", gate__bad_dot_c=line + "\n")

    found = boundaries(context)

    assert "gate/bad.c" in found
    assert "gate may not use planner" in found
    assert "rule CON-11" in found


@pytest.mark.parametrize(
    "line",
    ['#include "sum.h"', '#include "../planner/plan.h"', '#include "gate/none.h"', "#include NAME"],
)
def test_tol1_an_include_that_cannot_be_followed_is_refused(tmp_path: Path, line: str) -> None:
    context = project(tmp_path, planner__plan_dot_h="#pragma once\n", gate__bad_dot_c=line + "\n")

    assert "gate/bad.c:1: includes something that can't be followed" in boundaries(context)


@pytest.mark.parametrize(
    "line",
    [
        "#include <./planner/plan.h>",
        "#include <gate/../planner/plan.h>",
        "#include <planner/./plan.h>",
        "#include <HERE/planner/plan.h>",
        "#include <planner/gone.h>",
        "#include <gate/link.h>",
        '#include "gate/link.h"',
        '#include "gate/body.inc"',
    ],
)
def test_tol1_another_spelling_of_a_path_is_refused(tmp_path: Path, line: str) -> None:
    context = project(
        tmp_path,
        planner__plan_dot_h="#pragma once\n",
        gate__body_dot_inc="int gate_body;\n",
        gate__bad_dot_c=line.replace("HERE", str(tmp_path)) + "\n",
    )
    (tmp_path / "gate/link.h").symlink_to(tmp_path / "planner/plan.h")

    assert "gate/bad.c:1: includes something that can't be followed" in boundaries(context)


def test_tol1_a_path_that_the_compiler_finds_nearer_is_refused(tmp_path: Path) -> None:
    """In quotes, the compiler looks beside the file first."""
    context = project(
        tmp_path,
        gate__gate__sum_dot_h="#pragma once\n",
        gate__near_dot_c='#include "gate/sum.h"\n',
    )

    assert "gate/near.c:1: includes something that can't be followed" in boundaries(context)


def test_tol1_an_include_in_a_comment_is_not_an_include(tmp_path: Path) -> None:
    line = '/* #include "planner/plan.h" */\n// #include "planner/plan.h"\n'

    assert boundaries(project(tmp_path, gate__ok_dot_c=line)) == ""


def test_tol1_good_c_passes(tmp_path: Path) -> None:
    result = native.check_native(project(tmp_path))

    assert text(result.findings) == ""
    assert result.examined == "2 files"


def test_tol2_no_c_files_is_not_applicable(tmp_path: Path) -> None:
    assert native.check_native(Context(write(tmp_path, two_folders()))).not_applicable


@pytest.mark.parametrize(
    "line",
    [
        "#if 0\n#endif",
        "#ifdef __linux__\n#endif",
        "#ifndef GATE_H\n#endif",
        "%:define A 1",
        '#pragma GCC diagnostic ignored "-Wall"',
        '_Pragma("GCC diagnostic ignored")',
        '__asm__("nop");',
        "int a; // GCOV_EXCL_LINE",
        "int a; /* LCOV_EXCL_START */",
        "extern int planner_plan(void);",
        "__attribute__((unused)) static int a;",
    ],
)
def test_tol1_what_would_hide_c_from_the_checks_is_refused(tmp_path: Path, line: str) -> None:
    found = problems(project(tmp_path, gate__bad_dot_c=line + "\n"))

    assert "gate/bad.c:1" in found
    assert "hides code from the checks" in found


def test_tol1_words_inside_a_text_hide_nothing(tmp_path: Path) -> None:
    line = 'const char *gate_word(void);\nconst char *gate_word(void) { return "extern #if"; }\n'

    assert problems(project(tmp_path, gate__ok_dot_c=line)) == ""


def test_tol1_a_header_may_name_a_table_but_holds_no_code(tmp_path: Path) -> None:
    table = "#pragma once\n\nextern const int gate_table[2];\n"
    code = "#pragma once\n\nstatic inline int gate_one(void) {\n    return 1;\n}\n"

    assert problems(project(tmp_path, gate__table_dot_h=table)) == ""
    assert "gate_one is code in a header" in problems(project(tmp_path, gate__table_dot_h=code))


def test_tol1_a_long_c_file_and_function_are_refused(tmp_path: Path) -> None:
    body = "    a += 1;\n" * 60
    long = f"int gate_long(int a);\nint gate_long(int a) {{\n{body}    return a;\n}}\n"

    found = problems(project(tmp_path, gate__long_dot_c=long + "\n" * 400))

    assert "gate_long is 63 lines, over 60" in found
    assert "464 lines, over 400" in found


def test_tol1_a_warning_from_the_compiler_is_refused(tmp_path: Path) -> None:
    bad = "int gate_bad(void);\nint gate_bad(void) {\n    int unused;\n    return 1;\n}\n"

    found = problems(project(tmp_path, gate__bad_dot_c=bad))

    assert "gate: does not build" in found
    assert "unused" in found


def test_tol1_using_another_folder_without_including_it_is_refused(tmp_path: Path) -> None:
    plan = "int planner_plan(void);\nint planner_plan(void) { return 1; }\n"
    named = "int planner_plan(void);\nint gate_sly(void);\n"
    sly = named + "int gate_sly(void) { return planner_plan(); }\n"

    found = problems(project(tmp_path, planner__plan_dot_c=plan, gate__sly_dot_c=sly))

    assert "gate: does not build" in found
    assert "planner_plan" in found


def test_tol1_a_folder_builds_with_the_folders_it_may_use(tmp_path: Path) -> None:
    plan = (
        '#include "gate/sum.h"\n\nint planner_plan(void);\n'
        "int planner_plan(void) { return gate_add(1, 1); }\n"
    )

    assert problems(project(tmp_path, planner__plan_dot_c=plan)) == ""


def test_tol1_a_folder_reached_two_ways_is_built_once(tmp_path: Path) -> None:
    uses = {"base": [], "left": ["base"], "right": ["base"], "top": ["left", "right"]}
    levels = {name: ("Standard", may, list[str]()) for name, may in uses.items()}
    files = {"tools/boundaries.json": policy(**levels)}
    for name, may in uses.items():
        called = [f"{other}_one" for other in may]
        declared = "".join(f"int {each}(void);\n" for each in [*called, f"{name}_one"])
        total = " + ".join(["1", *(f"{each}()" for each in called)])
        files[f"{name}/SPEC.md"] = spec(may, [])
        files[f"{name}/one.c"] = f"{declared}int {name}_one(void) {{ return {total}; }}\n"

    assert problems(Context(write(tmp_path, files))) == ""


def test_tol2_a_missing_compiler_or_reader_is_not_a_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    context = project(tmp_path)
    for reader in ("/no/such/gcov", "false"):
        monkeypatch.setattr(native, "READER", reader)
        with pytest.raises(ToolMissingError):
            quality.check_tests(context)
    monkeypatch.setattr(native, "COMPILER", "/no/such/gcc")
    with pytest.raises(ToolMissingError):
        native.check_native(context)


def test_tol1_c_that_the_tests_run_is_counted(tmp_path: Path) -> None:
    result = quality.check_tests(project(tmp_path))

    assert text(result.findings) == ""
    assert "gate 100%" in result.examined


def test_tol1_c_lines_and_branches_that_no_test_runs_are_refused(tmp_path: Path) -> None:
    half = CODE.replace("return a + b;", "if (a > 5) b = a * 7;\n    return a + b;")
    unused = CODE + "\nint gate_unused(void) {\n    return 0;\n}\n"

    for code in (half, unused):
        assert "gate: tests run" in text(
            quality.check_tests(project(tmp_path, gate__sum_dot_c=code)).findings
        )


def test_tol1_a_c_file_that_no_test_loads_is_refused(tmp_path: Path) -> None:
    other = "int gate_other(void);\nint gate_other(void) { return 1; }\n"

    found = text(quality.check_tests(project(tmp_path, gate__other_dot_c=other)).findings)

    assert "gate/other.c: no test loads this file" in found


def test_tol1_a_c_file_with_only_a_table_has_nothing_to_prove(tmp_path: Path) -> None:
    context = project(tmp_path, gate__table_dot_c="const int gate_table[2] = {1, 2};\n")

    assert native.sources(context.root) == ["gate/sum.c"]
    assert text(quality.check_tests(context).findings) == ""


SIGNED = "int gate_hidden(void);\n#define SIGN int gate_hidden(void)\nSIGN { return 7; }\n"


def test_tol1_a_function_that_only_the_compiler_sees_needs_a_test(tmp_path: Path) -> None:
    context = project(tmp_path, gate__hidden_dot_c=SIGNED)

    assert native.sources(context.root) == ["gate/hidden.c", "gate/sum.c"]
    found = text(quality.check_tests(context).findings)
    assert "gate/hidden.c: no test loads this file" in found


def test_tol1_a_function_that_only_the_compiler_sees_has_a_size_too(tmp_path: Path) -> None:
    long = SIGNED.replace("return 7;", "int a = 0;\n" + "    a += 1;\n" * 60 + "    return a;\n")

    found = problems(project(tmp_path, gate__hidden_dot_c=long))

    assert "gate_hidden is 63 lines, over 60" in found


def test_tol1_code_that_a_header_makes_through_a_macro_is_refused(tmp_path: Path) -> None:
    header = "#pragma once\n\n#define SIGN static inline int gate_sly(void)\nSIGN { return 7; }\n"
    user = (
        '#include "gate/sly.h"\n\nint gate_use(void);\nint gate_use(void) { return gate_sly(); }\n'
    )

    found = problems(project(tmp_path, gate__sly_dot_h=header, gate__use_dot_c=user))

    assert "gate/sly.h: gate_sly is code in a header" in found


@pytest.mark.parametrize(
    "line",
    [
        "#define BODY {return 7;}",
        "#define BODY \\\n    { return 7; }",
        "#define BODY <%return 7;%>",
    ],
)
def test_tol1_a_macro_may_not_hold_code(tmp_path: Path, line: str) -> None:
    found = problems(project(tmp_path, gate__bad_dot_c=line + "\n"))

    assert "gate/bad.c:1: hides code from the checks" in found


def test_tol1_braces_in_the_text_of_a_macro_hide_nothing(tmp_path: Path) -> None:
    line = '#define GATE_EMPTY "{}"\n'

    assert problems(project(tmp_path, gate__empty_dot_h="#pragma once\n" + line)) == ""


def test_tol1_a_c_file_that_does_not_compile_still_needs_a_test(tmp_path: Path) -> None:
    context = project(tmp_path, gate__broken_dot_c="int gate_broken(void) { return }\n")

    assert "gate/broken.c" in native.sources(context.root)


def test_tol1_the_same_c_file_built_twice_is_counted_together(tmp_path: Path) -> None:
    both = CODE.replace("return a + b;", "if (a > 0) b = b + a;\n    return b;")
    second = (
        LOADER.replace("sum.o", "two.o")
        .replace("sum.so", "two.so")
        .replace("test_gate1_adds", "test_gate1_adds_nothing")
        .replace("gate_add(1, 2)", "gate_add(0, 3)")
    )
    context = project(tmp_path, gate__sum_dot_c=both, gate__test_two_dot_py=second)

    result = quality.check_tests(context)

    assert text(result.findings) == ""
    assert "gate 100%" in result.examined


def test_tol1_new_c_without_a_red_commit_is_refused(tmp_path: Path) -> None:
    start = new_repo(tmp_path, two_folders())
    commit(tmp_path, "green: add", {"gate/sum.c": CODE, "gate/sum.h": HEADER})

    found = text(history.check_red(Context(tmp_path, start)).findings)

    assert "no red: commit" in found

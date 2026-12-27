"""The faults that are put in on purpose, and who notices them."""

import ast
import os
import sys
from pathlib import Path

import pytest

from tellback import faults
from tellback.data import Data
from tellback.faults import Faults, broken

CODE = '''
import shop


async def pour(cups, pot):
    """Pour."""
    if cups > 5 and pot:
        raise ValueError
    with pot.lock:
        pot.fill(cups)
    async with pot.guard:
        left = pot.count(cups, timeout=3)
    try:
        return pot.give(left)
    except OSError as error:
        return error
'''
PLACES: dict[str, tuple[type[ast.AST], str, str]] = {
    "caught": (ast.ExceptHandler, "raise\n", "let the error through instead of handling it"),
    "check": (ast.If, "if False:", "took this check away"),
    "part": (ast.Compare, "if True and pot:", "stopped asking for this"),
    "held": (ast.With, "if True:\n        pot.fill", "took the lock away"),
    "setting": (ast.keyword, "timeout=3 * 0", "gave 3 * 0 instead"),
    "passed": (ast.AsyncFunctionDef, "except Exception:", "kept the error quiet"),
}


def place(kind: str, node: ast.AST) -> Data:
    where = ("lineno", "col_offset", "end_lineno", "end_col_offset")
    return {"at": (kind, *(getattr(node, x, 0) for x in where))}


def first(kind: type[ast.AST]) -> ast.AST:
    return next(x for x in ast.walk(ast.parse(CODE)) if isinstance(x, kind))


@pytest.mark.parametrize("kind", PLACES)
def test_each_kind_of_fault_changes_one_place_and_says_what_it_did(kind: str) -> None:
    node, now, says = PLACES[kind]
    text, did = broken(CODE, place(kind, first(node)), {"time.*": "{} * 0"})
    assert now in f"{text}\n"
    assert did == says
    assert now not in f"{ast.unparse(ast.parse(CODE))}\n"


def test_a_step_is_left_out_with_or_without_an_answer() -> None:
    calls = [x for x in ast.walk(ast.parse(CODE)) if isinstance(x, ast.Expr | ast.Call)]
    said = {ast.unparse(x): broken(CODE, place("asks", x), {}) for x in calls}
    text, did = said["pot.fill(cups)"]
    assert "pot.fill" not in text
    assert did == "left this step out"
    text, did = said["pot.give(left)"]
    assert "return None" in text
    assert did == "left this step out, so nothing came back"


def test_a_setting_without_a_rule_becomes_nothing() -> None:
    text, did = broken(CODE, place("setting", first(ast.keyword)), {})
    assert "timeout=None" in text
    assert did == "gave None instead"


@pytest.mark.parametrize("kind", [*PLACES, "asks"])
def test_a_place_that_holds_something_else_stays_as_it_is(kind: str) -> None:
    text, did = broken(CODE, place(kind, first(ast.Import)), {})
    assert (text, did) == (ast.unparse(ast.parse(CODE)), "")


@pytest.fixture
def copies(tmp_path: Path) -> Faults:
    """Copies of a project whose only test runs one line of Python."""
    (tmp_path / "shop.py").write_text("OPEN = True\nif OPEN:\n    SAID = 1\n", "utf-8")
    return Faults(tmp_path, ["shop.py"], lambda tests: [sys.executable, "-c", tests[0]])


def test_a_place_that_is_gone_can_not_be_broken(copies: Faults) -> None:
    assert copies.one("shop.py", {"at": ("check", 9, 0, 9, 1)}, ["pass"], {}) == {
        "did": "",
        "by": "",
        "tests": 0,
    }
    copies.close()
    assert not copies.folder.exists()


def test_who_noticed_is_read_from_what_the_tests_say(copies: Faults, tmp_path: Path) -> None:
    fails = "import sys; print('noise'); print('FAILED {}'); sys.exit(1)"
    assert copies.run(tmp_path, ["pass"]) == ""
    assert copies.run(tmp_path, [fails.format("a::b - it broke")]) == "a::b"
    assert copies.run(tmp_path, ["import sys; sys.exit(3)"]) == "the project didn't start"
    copies.close()


def test_a_test_that_never_ends_noticed_it_too(
    copies: Faults, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(faults, "LONGEST", 0.5)
    file = tmp_path / "number"
    waits = f"import os, time; open({str(file)!r}, 'w').write(str(os.getpid())); time.sleep(60)"
    assert copies.run(tmp_path, [waits]) == "a test that never ended"
    copies.close()
    with pytest.raises(ProcessLookupError):
        os.kill(int(file.read_text("utf-8")), 0)


def test_a_test_that_fails_anyway_is_left_out_until_one_is_left(tmp_path: Path) -> None:
    (tmp_path / "shop.py").write_text("OPEN = True\nif OPEN:\n    SAID = 1\n", "utf-8")

    def run(tests: list[str]) -> list[str]:
        """The first two always fail, and the last one looks at what the shop said."""
        looks = "import shop, sys\n"
        always = "".join(f"print('FAILED {t}'); sys.exit(1)\n" for t in tests[:1] if t != "c")
        last = "if not hasattr(shop, 'SAID'): print('FAILED c'); sys.exit(1)"
        return [sys.executable, "-c", f"{looks}{always}{last}"]

    copies = Faults(tmp_path, ["shop.py"], run)
    where = place("check", ast.parse("OPEN = True\nif OPEN:\n    SAID = 1\n").body[1])
    found = copies.one("shop.py", where, ["a", "b", "c"], {})
    assert (found["by"], found["tests"]) == ("c", 1)
    assert copies.one("shop.py", where, ["c"], {})["by"] == "c"
    again = copies.one("shop.py", where, ["a", "b"], {})  # both are known to fail by now
    assert again == {"did": "", "by": "", "tests": 0}
    assert copies.steady == {"a": False, "b": False, "c": True}
    copies.close()

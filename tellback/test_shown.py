"""Whether the run of a tagged test shows the trouble that its tag names. Each of these is real."""

from pathlib import Path

import pytest

from tellback.claimed import KINDS
from tellback.facts import LOOKS
from tellback.shown import shown
from tellback.test_support import MARKERS, change, tellback

START = """
import socket
import subprocess
import sys
import threading
import time

import pytest

from till import Till, ask


@pytest.mark.proves("TEA-2", kind="{kind}")
def test_it(tmp_path):
    till = Till(tmp_path)
"""
AT_ONCE = """
    both = threading.Barrier(2, timeout=5)
    till = Till(tmp_path, both.wait)
    two = [threading.Thread(target=till.add, args=(g, "o1")) for g in ("ann", "bob")]
    [t.start() for t in two]
    [t.join() for t in two]
"""
ONE_BY_ONE = """
    two = [threading.Thread(target=till.add, args=(g, "o1")) for g in ("ann", "bob")]
    [(t.start(), t.join()) for t in two]
"""
REFUSED = """
    with socket.socket() as door:
        door.bind(("127.0.0.1", 0))
        assert ask(door.getsockname()[1]) == "closed"
"""
MADE_UP = """
    def broken(*_, **__):
        raise ConnectionRefusedError("as if")
    old, socket.create_connection = socket.create_connection, broken
    try:
        assert ask(1) == "closed"
    finally:
        socket.create_connection = old
"""
STOPPED = """
    stops = "from till import Till, stop; import sys; Till(sys.argv[1], stop).add('ann', 'o1')"
    done = subprocess.run([sys.executable, "-c", stops, str(tmp_path)], check=False)
    assert done.returncode == 1
"""
ENDED = STOPPED.replace(", stop).add", ").add").replace("== 1", "== 0")
STEPS = """
    for number in range(3):
        till.add("ann", f"o{number}")
"""
TWO_GUESTS = """
    for guest in ("ann", "bob"):
        till.add(guest, "o1")
    till.drop("ann", "o1")
    assert till.read("bob") == ["o1"]
    till.drop("bob", "o1")
"""
MUCH = """
    (tmp_path / "ann").write_text("o1\\n" * 100_000)
    till.add("bob", "o1")
    assert len(till.read("ann")) == 100_000
    assert len(till.read("bob")) == 1
"""
POURED = """
    from till import pour
    assert pour("ann", "o1") == pour("bob", "o1")
"""
AGAIN = """
    till.add("ann", "o1")
    till.add("ann", "o1")
"""


def tries(tea: Path, kind: str, does: str) -> tuple[list[str], list[str]]:
    """Have one test claim one kind of trouble, and look at what its run shows."""
    (tea / "test_till.py").write_text(START.lstrip().replace("{kind}", kind) + does, "utf-8")
    return shown(tea)


@pytest.mark.parametrize(
    ("kind", "does", "says"),
    [
        ("at once", AT_ONCE, "2 threads or programs were in till.py::Till.add at the same time"),
        ("broken line", REFUSED, "ConnectionRefusedError reached till.py::ask"),
        ("broken line", STOPPED, "a program was stopped in the middle of till.py::stop"),
        ("many steps", STEPS, "what is kept was changed 3 times"),
        ("another's data", TWO_GUESTS, "1 of 1 ids were used for two owners"),
        ("very much", MUCH, "till.py::Till.read held 100000 things and took "),
        ("again", AGAIN, "till.py::Till.add got the same id 2 times"),
    ],
)
def test_trouble_that_was_really_made_is_seen(tea: Path, kind: str, does: str, says: str) -> None:
    told, wrong = tries(tea, kind, does)
    assert not wrong
    (line,) = [x for x in told if "test_till.py::test_it" in x]
    assert line.startswith(f"  TEA-2, {kind}: claimed by test_till.py::test_it. In its run, {says}")


@pytest.mark.parametrize(
    ("kind", "does", "why"),
    [
        ("at once", ONE_BY_ONE, "nothing ran at the same time"),
        ("broken line", MADE_UP, "no error came from the system, and no program was stopped"),
        ("broken line", ENDED, "no error came from the system, and no program was stopped"),
        ("many steps", AGAIN, "what is kept was changed fewer than 3 times"),
        ("another's data", STEPS, "no id was used for two owners"),
        ("very much", STEPS, "nothing held 100000 things"),
        ("again", TWO_GUESTS, "no id came to the same function twice"),
    ],
)
def test_a_tag_whose_trouble_was_never_made_fails(
    tea: Path, kind: str, does: str, why: str
) -> None:
    _, (wrong,) = tries(tea, kind, does)
    assert wrong.startswith(f"test_till.py::test_it: its tag says “{kind}”, but {why}")


def test_an_operation_that_was_left_out_is_named(tea: Path) -> None:
    left = TWO_GUESTS.replace('    till.drop("bob", "o1")\n', "")
    _, (wrong,) = tries(tea, "another's data", left)
    assert wrong.startswith("TEA-2, another's data: ")
    assert "till.py::Till.drop was not tried for two owners" in wrong


def test_a_test_that_fails_shows_nothing(tea: Path) -> None:
    _, (wrong,) = tries(tea, "many steps", STEPS + "    assert till.read('ann') == []\n")
    assert wrong == "test_till.py::test_it: it failed, so it shows nothing"


def test_the_command_says_what_the_runs_show(tea: Path) -> None:
    tries(tea, "at once", ONE_BY_ONE)
    done = tellback("claims", "--run", at=tea)
    assert done.returncode == 1
    assert "but nothing ran at the same time" in done.stdout
    tries(tea, "at once", AT_ONCE)
    done = tellback("claims", "--run", at=tea)
    assert done.returncode == 0
    assert "In its run, 2 threads or programs" in done.stdout


def test_every_kind_has_something_to_look_for() -> None:
    assert [*LOOKS] == [*KINDS]


def test_a_function_outside_a_class_has_no_operations_beside_it(tea: Path) -> None:
    (tea / "till.py").write_text(
        "def pour(guest, order):\n    return order\n\n\nTill = ask = str\n"
    )
    told, wrong = tries(tea, "another's data", POURED)
    assert not wrong
    assert "1 of 1 ids were used for two owners" in "".join(told)


@pytest.mark.parametrize(
    ("does", "why"),
    [
        ("    pytest.skip('not today')\n", "it was skipped, so it shows nothing"),
        ("    till._exit\n", "it failed, so it shows nothing"),
    ],
)
def test_a_test_that_did_not_get_to_its_end_shows_nothing(tea: Path, does: str, why: str) -> None:
    _, (wrong,) = tries(tea, "again", does)
    assert wrong == f"test_till.py::test_it: {why}"


def test_a_test_that_nobody_played_shows_nothing(tea: Path) -> None:
    change(tea / ".tellback/languages.toml", "tellback.happened . {tests}", "tellback.happened .")
    (tea / "pytest.ini").write_text(f"{MARKERS.lstrip()}testpaths = nowhere\n", "utf-8")
    (tea / "nowhere").mkdir()
    _, (wrong,) = tries(tea, "again", AGAIN)
    assert wrong == "test_till.py::test_it: it was not played, so it shows nothing"


def test_a_project_that_can_not_look_at_a_run_says_so(tea: Path) -> None:
    change(tea / ".tellback/languages.toml", "happened =", "other =")
    _, (wrong,) = tries(tea, "again", AGAIN)
    assert wrong == ".tellback/languages.toml: [python] has no command “happened” to look at a run"


def test_wrong_tags_are_told_before_anything_runs(tea: Path) -> None:
    told, (wrong,) = tries(tea, "agian", AGAIN)
    assert "there is no kind “agian”" in wrong
    assert "In its run" not in "".join(told)


def test_tags_that_nobody_can_read_are_told(tea: Path) -> None:
    change(tea / ".tellback/languages.toml", "tags =", "other =")
    told, (wrong,) = tries(tea, "again", AGAIN)
    assert not told
    assert "[python] has no command “tags”" in wrong


def test_what_a_class_keeps_to_itself_is_no_operation(tea: Path) -> None:
    inner = "class Other:\n    def pour(self, guest):\n        pass\n\n\nclass Till:\n"
    inner += "    def _count(self, guest):\n        pass\n\n    def close(self):\n        pass\n"
    change(tea / "till.py", "class Till:\n", inner)
    assert tries(tea, "another's data", TWO_GUESTS)[1] == []


def test_a_language_without_claims_needs_no_run(tea: Path) -> None:
    other = '[tea]\nfiles = [".tea"]\nsuite = ["cups"]\ntags = "python -c pass"\n\n[python]\n'
    change(tea / ".tellback/languages.toml", "[python]\n", other)
    assert tries(tea, "again", AGAIN)[1] == []

"""The walkthrough's own rules, tried on a small invented repo so that a change to Homie never breaks them."""

import subprocess
import sys
from pathlib import Path

import pytest

from docs.walkthrough.make import libraries, links
from docs.walkthrough.make.atlas import Atlas
from docs.walkthrough.make.flow import flow
from docs.walkthrough.make.repo import Repo
from docs.walkthrough.record.watcher import Watcher

KETTLE = '''"""Boils water."""


class Kettle:
    """One kettle."""

    def boil(self, cups: int) -> str:
        """Heat the water."""
        for cup in range(cups):
            self.pour(cup)
        return "tea"

    def pour(self, cup: int) -> None:
        """Fill one cup."""
        self.last = cup
'''
FILES = {
    "SPEC.md": "# home\n\nA small home.\n",
    "harness/kettle/SPEC.md": "# kettle\n\nBoils.\n\n| Rule | Holds | Broken by |\n|---|---|---|\n| KET-1 | Hot. | Ice |\n",
    "harness/kettle/kettle.py": KETTLE,
    "harness/kettle/test_kettle.py": '"""Tests."""\n\n\ndef test_ket1_is_hot():\n    """It is."""\n',
}


@pytest.fixture
def small(tmp_path: Path) -> Path:
    """A repo with one class, one test and one rule."""
    for name, text in FILES.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    return tmp_path


def parts_of(root: Path) -> dict:
    return Atlas(Repo(root), [], []).make()


def broken(parts: dict, blocks: dict) -> list[str]:
    return links.broken(parts, {"machines": [], "calls": []}, [], blocks)


def test_wlk1_every_name_leads_somewhere(small: Path):
    parts = parts_of(small)
    blocks = flow(Repo(small), parts)["flow"]
    assert parts["r:KET-1"]["tests"] == ["d:harness/kettle/test_kettle.py#test_ket1_is_hot"]
    assert broken(parts, blocks) == []


def test_wlk1_a_name_that_leads_nowhere_is_found(small: Path):
    parts = parts_of(small)
    blocks = flow(Repo(small), parts)["flow"]
    gone = "d:harness/kettle/kettle.py#Kettle.pour"
    del parts[gone]
    found = broken(parts, blocks)
    assert any("Kettle.boil" in line and gone in line for line in found)


def test_wlk2_the_page_shows_the_repo_as_it_is_now(small: Path):
    kettle = small / "harness/kettle/kettle.py"
    assert "d:harness/kettle/kettle.py#Kettle.boil" in parts_of(small)
    kettle.write_text(KETTLE.replace("boil", "simmer"), encoding="utf-8")
    now = parts_of(small)
    assert "d:harness/kettle/kettle.py#Kettle.simmer" in now
    assert "d:harness/kettle/kettle.py#Kettle.boil" not in now


def test_wlk2_the_inner_parts_keep_their_order(small: Path):
    blocks = flow(Repo(small), parts_of(small))
    kinds = [block["k"] for block in blocks["flow"]["d:harness/kettle/kettle.py#Kettle.boil"]]
    assert kinds == ["loop", "return"]
    assert blocks["keep"]["c:harness/kettle/kettle.py#Kettle"][0][0] == "last"


def test_wlk3_a_place_that_is_there_gets_its_line(small: Path):
    repo = Repo(small)
    assert repo.place("harness/kettle/kettle.py", "def boil", "tea") == {
        "file": "harness/kettle/kettle.py",
        "line": 7,
    }
    assert repo.stale == []


@pytest.mark.parametrize("file", ["harness/kettle/kettle.py", "harness/gone.py"])
def test_wlk3_a_place_that_is_gone_is_marked_and_listed(small: Path, file: str):
    repo = Repo(small)
    assert repo.place(file, "def freeze", "ice")["stale"] is True
    assert "ice" in repo.stale[0]


def test_wlk4_a_key_is_cut_wherever_it_shows(tmp_path: Path):
    door = tmp_path / "harness" / "door.py"
    door.parent.mkdir()
    door.write_text("def new_token(token, name):\n    return token + '-new'\n", encoding="utf-8")
    space: dict = {}
    exec(compile(door.read_text(encoding="utf-8"), str(door), "exec"), space)
    watcher = Watcher(tmp_path)
    watcher.record(lambda: space["new_token"]("abcd-the-rest-is-secret", "kitchen"))
    assert watcher.calls[0]["args"] == {"token": "abcd…", "name": "kitchen"}
    assert "secret" not in str(watcher.calls)


def test_wlk4_watching_stops_when_the_work_breaks(tmp_path: Path):
    watcher, before = Watcher(tmp_path), sys.gettrace()
    with pytest.raises(ZeroDivisionError):
        watcher.record(lambda: 1 / 0)
    assert sys.gettrace() is before


def test_wlk5_a_changed_library_is_refused():
    with pytest.raises(libraries.WrongLibraryError):
        libraries.check(libraries.LIBRARIES[0], b"one byte changed")


def test_wlk2_a_new_or_moved_file_is_read_and_counted(small: Path):
    git = ["git", "-C", str(small), "-c", "user.name=a", "-c", "user.email=a@example.com"]
    subprocess.run([*git, "commit", "-qm", "first"], check=True)
    before = Repo(small).state()
    subprocess.run([*git, "mv", "SPEC.md", "MOVED.md"], check=True)
    (small / "harness/kettle/lid.py").write_text('"""A lid."""\n', encoding="utf-8")
    after = Repo(small).state()
    assert before["changed"] == []
    assert after["changed"] == ["MOVED.md", "harness/kettle/lid.py"]
    assert before["code"] != after["code"]
    assert "m:harness/kettle/lid.py" in parts_of(small)

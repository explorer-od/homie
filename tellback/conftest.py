"""The small shop, ready to play its tests."""

import io
import json
import sys
import threading
import webbrowser
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType

import pytest

from tellback import record
from tellback.data import Data
from tellback.reader import git
from tellback.test_support import FILES, MARKERS, RULES, RUN, TILL, Play, change


@pytest.fixture
def shop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The shop, as a project of its own that ignores nothing."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.delenv("PYTHONDONTWRITEBYTECODE", raising=False)
    root = tmp_path / "shop"
    for name, text in FILES.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text.lstrip(), "utf-8")
    git(root, "init", "-q")
    return root


@pytest.fixture
def ruled(shop: Path) -> Path:
    """The shop with two rules, a tagged test, and a list that says it was started."""
    (shop / "SPEC.md").write_text(RULES.lstrip(), "utf-8")
    (shop / "pytest.ini").write_text(MARKERS.lstrip(), "utf-8")
    (shop / ".tellback/started.toml").write_text('parts = ["."]\n', "utf-8")
    tagged = 'import pytest\n\n\n@pytest.mark.proves("TEA-1", kind="very much")\ndef test_too_many'
    change(shop / "test_shop.py", "def test_too_many", tagged)
    change(shop / ".tellback/languages.toml", "suite", "tags = "
           '"python -m tellback.tags . {tests}"\nsuite')  # fmt: skip
    return shop


@pytest.fixture
def tea(ruled: Path) -> Path:
    """The shop with a till, whose names Tellback knows."""
    (ruled / "till.py").write_text(TILL.lstrip(), "utf-8")
    (ruled / ".tellback/run.toml").write_text(RUN.lstrip(), "utf-8")
    kept = 'files = ["till.py"]\nnames = ["add", "drop"]\n'
    change(ruled / ".tellback/types.toml", 'files = ["shop.py"]\nnames = ["keep"]\n', kept)
    looks = 'happened = "python -m tellback.happened . {tests}"\nsuite = ["test_till.py"]'
    change(ruled / ".tellback/languages.toml", 'suite = ["test_shop.py"]', looks)
    (ruled / "test_shop.py").unlink()
    return ruled


@pytest.fixture
def opened(tmp_path: Path) -> Path:
    """A file in which this computer's browser writes the addresses that it is given."""
    file = tmp_path / "opened"
    note = webbrowser.GenericBrowser(["/bin/sh", "-c", f"echo $0 >> {file}", "%s"])
    webbrowser.register("note", None, note, preferred=True)
    return file


@pytest.fixture
def play(shop: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Play]:
    """Runs a program that plays tests in this program, where each of its lines can be seen."""

    def given(program: ModuleType, *tests: str) -> list[Data]:
        out, known = io.StringIO(), set(sys.modules)
        monkeypatch.chdir(shop)
        monkeypatch.setattr(record, "OUT", out)
        program.main([str(shop), *tests])
        for name in set(sys.modules) - known:
            del sys.modules[name]
        lines = out.getvalue().splitlines()
        return [json.loads(x.removeprefix(record.MARK)) for x in lines if x]

    threads = threading.gettrace()
    yield given
    threading.settrace(threads)

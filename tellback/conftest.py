"""The small shop, ready to play its tests."""

import webbrowser
from pathlib import Path

import pytest

from tellback.reader import git
from tellback.test_support import FILES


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
def opened(tmp_path: Path) -> Path:
    """A file in which this computer's browser writes the addresses that it is given."""
    file = tmp_path / "opened"
    note = webbrowser.GenericBrowser(["/bin/sh", "-c", f"echo $0 >> {file}", "%s"])
    webbrowser.register("note", None, note, preferred=True)
    return file

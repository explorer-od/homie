"""Reading the repository the walkthrough sits in."""

import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OWN = "docs/walkthrough/"


@dataclass
class Repo:
    """One checkout of homie: its tracked files and their text."""

    root: Path
    files: list[str] = field(default_factory=list[str])
    stale: list[str] = field(default_factory=list[str])

    def __post_init__(self) -> None:
        """List the tracked files once. The walkthrough does not show itself."""
        listed = self._git("ls-files", "-z").split("\0")
        self.files = [
            f for f in listed if f and not f.startswith(OWN) and (self.root / f).is_file()
        ]

    def _git(self, *args: str) -> str:
        command = ["git", "-C", str(self.root), *args]
        return subprocess.run(command, capture_output=True, text=True, check=True).stdout

    def state(self) -> dict[str, object]:
        """What the page is built from: the branch, the commit, and every file that differs from it."""
        listed = self._git("status", "--porcelain", "--untracked-files=all").splitlines()
        changed = [line[3:].split(" -> ")[-1].strip('"') for line in listed]
        return {
            "commit": self._git("rev-parse", "HEAD").strip(),
            "branch": self._git("branch", "--show-current").strip() or "no branch",
            "changed": sorted(name for name in changed if not name.startswith(OWN)),
            "root": self.root.name,
        }

    def read(self, path: str) -> str:
        """The text of one file."""
        return (self.root / path).read_text(encoding="utf-8")

    def has(self, path: str) -> bool:
        """True when the file is there."""
        return (self.root / path).is_file()

    def place(self, file: str, find: str, note: str) -> dict[str, object]:
        """Where a hand-written sentence points to. A place that is gone is marked, never guessed."""
        text = self.read(file) if self.has(file) else ""
        if find not in text:
            self.stale.append(f"{note}: “{find}” is no longer in {file}")
            return {"file": file, "line": 1, "stale": True}
        return {"file": file, "line": text[: text.index(find)].count("\n") + 1}


def words(name: str) -> dict[str, object]:
    """One file of hand-written sentences."""
    return json.loads((HERE / "words" / f"{name}.json").read_text(encoding="utf-8"))


def save(out: Path, name: str, data: object) -> None:
    """Write one data file of the page."""
    out.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    (out / f"{name}.json").write_text(text, encoding="utf-8")

"""Reading the repository the walkthrough sits in."""

import hashlib
import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OWN = "docs/walkthrough/"
RUN = ("harness/", "items/", "contracts/", "tests/standins/")


def runs(path: str) -> bool:
    """True for a file whose content decides what homie does."""
    return path.startswith(RUN) and path.endswith((".py", ".json"))


@dataclass
class Repo:
    """One checkout of homie: its files, new ones included, and their text."""

    root: Path
    files: list[str] = field(default_factory=list[str])
    stale: list[str] = field(default_factory=list[str])

    def __post_init__(self) -> None:
        """List the files once, without those git ignores. The walkthrough does not show itself."""
        listed = self._git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split(
            "\0"
        )
        self.files = [
            f for f in listed if f and not f.startswith(OWN) and (self.root / f).is_file()
        ]

    def _git(self, *args: str) -> str:
        command = ["git", "-C", str(self.root), *args]
        return subprocess.run(command, capture_output=True, text=True, check=True).stdout

    def state(self) -> dict[str, object]:
        """What the page is built from: the branch, the commit, and every file that differs from it."""
        listed = iter(self._git("status", "--porcelain", "-z", "--untracked-files=all").split("\0"))
        changed = []
        for line in listed:
            if line:
                changed.append(line[3:])
                if line[0] in "RC":
                    next(listed)  # the old name of a file that was moved
        return {
            "commit": self._git("rev-parse", "HEAD").strip(),
            "branch": self._git("branch", "--show-current").strip() or "no branch",
            "changed": sorted(changed),
            "root": self.root.name,
            "code": self._print(),
        }

    def code_commit(self) -> str:
        """The last commit that changed any file homie runs."""
        return self._git(
            "log",
            "-1",
            "--format=%H",
            "--",
            *(folder + end for folder in RUN for end in ("*.py", "*.json")),
        ).strip()

    def content(self) -> str:
        """A short number that changes with any file of the checkout, the walkthrough and new files included."""
        found = hashlib.sha256()
        listed = self._git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
        for name in sorted({name for name in listed.split("\0") if name}):
            path = self.root / name
            found.update(name.encode() + b"\0")
            found.update(hashlib.sha256(path.read_bytes()).digest() if path.is_file() else b"gone")
        return found.hexdigest()[:16]

    def _print(self) -> str:
        """A short number that changes with any file that homie runs."""
        found = hashlib.sha256()
        for name in sorted(f for f in self.files if runs(f)):
            found.update(name.encode() + b"\0" + (self.root / name).read_bytes())
        return found.hexdigest()[:16]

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

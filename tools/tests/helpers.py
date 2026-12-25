"""Small throwaway repositories for good and bad samples."""

import json
import subprocess
from pathlib import Path


def write(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


def git(root: Path, *args: str) -> str:
    command = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args]
    return subprocess.run(command, cwd=root, check=True, capture_output=True, text=True).stdout


def commit(root: Path, message: str, files: dict[str, str]) -> str:
    write(root, files)
    git(root, "add", "-A")
    git(root, "commit", "-qm", message)
    return git(root, "rev-parse", "HEAD").strip()


def new_repo(root: Path, files: dict[str, str]) -> str:
    git(root, "init", "-q", "-b", "main")
    return commit(root, "docs: start", files)


def policy(**folders: tuple[str, list[str], list[str]]) -> str:
    """folders: name (with __ for /) -> (level, may_use, rules)."""
    levels = {
        "Critical": {"lines": 100, "deliberate_bugs": 90},
        "Standard": {"lines": 90, "deliberate_bugs": 70},
    }
    mapped = {
        name.replace("__", "/"): {"level": level, "may_use": uses, "rules": rules}
        for name, (level, uses, rules) in folders.items()
    }
    return json.dumps({"levels": levels, "folders": mapped})


def spec(may_use: list[str], rules: list[str]) -> str:
    uses = ", ".join(f"[{u}](../{u}/SPEC.md)" for u in may_use) or "nothing else"
    rows = "".join(f"| {r} | holds | broken |\n" for r in rules)
    return (
        f"# f\n\n- **May use:** {uses}\n\n## Rules\n\n| Rule | What | How |\n|---|---|---|\n{rows}"
    )


def two_folders() -> dict[str, str]:
    return {
        "tools/boundaries.json": policy(
            gate=("Critical", [], ["GATE-1"]), planner=("Standard", ["gate"], ["PLN-1"])
        ),
        "gate/SPEC.md": spec([], ["GATE-1"]),
        "planner/SPEC.md": spec(["gate"], ["PLN-1"]),
    }

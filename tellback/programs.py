"""Starts other programs: git, and Python with the project's own tests. Nothing else here does."""

import shutil
import subprocess
from pathlib import Path


def git(root: Path, *args: str) -> str:
    """What git says about this checkout, or nothing where git has nothing to say."""
    command = [shutil.which("git") or "git", "-C", str(root), *args]
    done = subprocess.run(command, capture_output=True, check=False)
    return done.stdout.decode()


def start(
    command: list[str], folder: Path, env: dict[str, str], *, alone: bool = False
) -> subprocess.Popen[str]:
    """Start a program. One that is alone can be stopped together with all it started."""
    return subprocess.Popen(
        command,
        cwd=folder,
        env=env,
        text=True,
        start_new_session=alone,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )

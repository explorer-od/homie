"""Deliberate bugs: what share of planted mistakes did the tests notice?"""

import json
import sys
from pathlib import Path

NEEDED = 90
REPORT = "mutants/mutmut-cicd-stats.json"


def judge(root: Path) -> int:
    """Decide whether enough deliberate bugs were caught."""
    path = root / REPORT
    counts: dict[str, int] = json.loads(path.read_text()) if path.is_file() else {}
    tried = counts.get("total", 0) - counts.get("skipped", 0)
    caught = counts.get("killed", 0) + counts.get("timeout", 0)
    score = 100 * caught // tried if tried else 0
    passed = score >= NEEDED
    word = "passed" if passed else "FAILED"
    sys.stdout.write(f"{word}  deliberate bugs: {score}% caught, needs {NEEDED}% (rule TOL-2)\n")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(judge(Path.cwd()))

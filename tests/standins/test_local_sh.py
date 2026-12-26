"""The one command that starts the house refuses a word it doesn't know (TST-1)."""

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).with_name("local.sh")
REFUSED = 2


def test_tst1_an_unknown_word_is_refused_before_anything_starts(tmp_path: Path) -> None:
    done = subprocess.run(
        ["/bin/sh", str(SCRIPT), "destroy"],
        env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )

    assert done.returncode == REFUSED
    assert "unknown word destroy" in done.stderr
    assert not (tmp_path / ".homie").exists()

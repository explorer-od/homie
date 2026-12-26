"""ADP-1: two processes, each with its own SQLCipher store on one data folder, race a setting.

Both read the same value and wait until the test lets them go, so both writes overlap for
certain. Only one may write over what both read; the other is told no and changes nothing.
"""

import subprocess
import sys
import time
from pathlib import Path

from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.ports.storage import PutIfRequest

ROOT = Path(__file__).resolve().parents[2]
KEY = "two-writer-processes-key-0042"
# argv: data folder, key, tag, mark file, go file.
CHILD = """
import sys, time
from pathlib import Path
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.ports.storage import PutIfRequest

data_dir, key, tag, mark, go = sys.argv[1:6]
store = SqlCipherStore(Path(data_dir), key)
seen = store.get_kv("home-alpha", "ns", "index", deadline_s=5.0)
Path(mark).touch()
deadline = time.monotonic() + 30
while not Path(go).exists():
    if time.monotonic() > deadline:
        sys.exit(3)
    time.sleep(0.005)
request = PutIfRequest("ns", "index", expected=seen, value=f"{seen},{tag}")
print("wrote" if store.put_kv_if("home-alpha", request, deadline_s=5.0) else "refused")
"""


def _start(data_dir: Path, tag: str) -> subprocess.Popen[str]:
    args = [str(data_dir), KEY, tag, str(data_dir.parent / f"{tag}.mark")]
    return subprocess.Popen(
        [sys.executable, "-c", CHILD, *args, str(data_dir.parent / "go")],
        cwd=ROOT,
        env={"PATH": ""},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _race(data_dir: Path, tags: tuple[str, ...]) -> dict[str, str]:
    procs = {tag: _start(data_dir, tag) for tag in tags}
    deadline = time.monotonic() + 30
    while len(list(data_dir.parent.glob("*.mark"))) < len(procs):
        for proc in procs.values():
            assert proc.poll() is None, proc.communicate()[1]
        assert time.monotonic() < deadline
        time.sleep(0.005)
    (data_dir.parent / "go").touch()
    answers: dict[str, str] = {}
    for tag, proc in procs.items():
        out, err = proc.communicate(timeout=30)
        assert proc.returncode == 0, err
        answers[tag] = out.strip()
    for path in [*data_dir.parent.glob("*.mark"), data_dir.parent / "go"]:
        path.unlink()
    return answers


def test_adp1_of_two_processes_that_read_one_setting_only_one_writes_over_it(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    setup = SqlCipherStore(data_dir, KEY)
    setup.put_kv("home-alpha", "ns", "index", "start", deadline_s=5.0)
    setup.put_kv("home-beta", "ns", "index", "start", deadline_s=5.0)
    for round_no in range(3):
        before = SqlCipherStore(data_dir, KEY).get_kv("home-alpha", "ns", "index", deadline_s=5.0)
        answers = _race(data_dir, (f"first{round_no}", f"second{round_no}"))
        winners = [tag for tag, answer in answers.items() if answer == "wrote"]
        assert len(winners) == 1, answers
        assert sorted(answers.values()) == ["refused", "wrote"]
        reopened = SqlCipherStore(data_dir, KEY)
        assert reopened.get_kv("home-alpha", "ns", "index", deadline_s=5.0) == (
            f"{before},{winners[0]}"
        )
    assert setup.get_kv("home-beta", "ns", "index", deadline_s=5.0) == "start"


def test_adp1_a_conditional_write_survives_a_restart_and_tells_no_value_from_empty(
    tmp_path: Path,
) -> None:
    data_dir = tmp_path / "data"
    store = SqlCipherStore(data_dir, KEY)
    assert not store.put_kv_if("home-alpha", PutIfRequest("ns", "k", "", "x"), deadline_s=5.0)
    assert store.get_kv("home-alpha", "ns", "k", deadline_s=5.0) is None
    assert store.put_kv_if("home-alpha", PutIfRequest("ns", "k", None, ""), deadline_s=5.0)
    assert not store.put_kv_if("home-alpha", PutIfRequest("ns", "k", None, "y"), deadline_s=5.0)
    assert store.put_kv_if("home-alpha", PutIfRequest("ns", "k", "", "z"), deadline_s=5.0)
    assert SqlCipherStore(data_dir, KEY).get_kv("home-alpha", "ns", "k", deadline_s=5.0) == "z"

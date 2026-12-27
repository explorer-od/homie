"""Regression tests for review findings, using an independent calculator project."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from tellback.live import Live
from tellback.record import Recorder

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def calc(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    root = tmp_path / "calc"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    config = root / ".tellback"
    config.mkdir()
    (config / "languages.toml").write_text(
        '[python]\nfiles=[".py"]\nrecord="python -m tellback.record . {tests}"\n'
    )
    (config / "types.toml").write_text('[kinds.works]\nstatus=["done"]\nmeans="Multiplied"\n')
    (root / "factor.json").write_text("2")
    (root / "calc.py").write_text(
        'def times(value, factor):\n    return {"total":value*factor,"status":"done"}\n'
    )
    (root / "test_calc.py").write_text('''"""Multiply.
Scenario: math
Starts: multiply {value}
Who: reader
Where: .
Wish: double a number
"""
from pathlib import Path
from calc import times
factor = int(Path("factor.json").read_text())

def test_first():
    """Double three.
    Kind: works
    Ends: total {total}
    """
    assert times(3, factor)["total"] == 6

def test_second():
    """Double four.
    Kind: works
    Ends: total {total}
    """
    assert times(4, factor)["total"] == 8
''')
    return root


def routes(live):
    return live.news()["scenarios"][0]["routes"]


def test_fixture_change_invalidates_cache_and_waits_for_quiet(calc):
    events = []
    live = Live(calc, lambda event, data: events.append(event))
    assert not live.play(live.known())
    live.allowed = True
    assert [r["starts"] for r in routes(live)] == ["multiply 3", "multiply 4"]
    config = calc / "factor.json"
    config.write_text("3")
    assert all(r["old"] for r in routes(Live(calc, lambda *_: None)))
    events.clear()
    live.again()
    assert all(r["old"] for r in routes(live))
    config.write_text("4")
    live.again()
    assert "run" not in events
    live.again()
    assert [r["result"] for r in routes(live)] == ["failed", "failed"]
    assert all(not r["old"] for r in routes(live))


def test_change_requires_permission_and_invalidates_partial_results(calc):
    live = Live(calc, lambda *_: None)
    assert not live.play(live.known())
    (calc / "new.txt").write_text("new")
    live.again()
    live.again()
    assert all(r["old"] for r in routes(live))
    assert not live.play(live.known()[:1])
    assert [r["old"] for r in routes(live)] == [False, True]


def test_no_discovery_is_an_error(calc):
    (calc / "test_calc.py").write_text("def test_plain(): assert True\n")
    result = subprocess.run(
        [sys.executable, "-m", "tellback", "check", "--project", str(calc)],
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    assert result.returncode and "No labelled" in result.stdout


def test_nested_credentials_are_omitted(calc):
    recorder = Recorder(calc)
    data = recorder.plain(
        {
            "headers": {"Authorization": "Bearer example-canary"},
            "nested": '{"access_token":"nested-canary"}',
        }
    )
    assert "canary" not in json.dumps(data)
    assert recorder.plain("ordinary private words", "memo") == "…"
    assert "canary" not in recorder.error(RuntimeError("exception-canary"))


def test_edit_during_recording_discards_results(calc):
    def edit(event, payload):
        if event == "run":
            (calc / "factor.json").write_text("9")

    live = Live(calc, edit)
    assert "changed during execution" in live.play(live.known())
    assert not live.runs


def test_command_edit_revokes_automatic_execution(calc):
    live = Live(calc, lambda *_: None)
    live.allowed = True
    with (calc / ".tellback/languages.toml").open("a") as config:
        config.write("\n# changed\n")
    live.again()
    live.again()
    assert not live.allowed and not live.runs


def test_metadata_only_language_uses_actual_return_value(calc):
    import shutil

    if not shutil.which("node"):
        pytest.skip("This recorder example uses the installed Node runtime")
    (calc / ".tellback/languages.toml").write_text(
        '[javascript]\nadapter="metadata"\nfiles=[".cjs"]\nrecord="node test.cjs {tests}"\n'
    )
    (calc / ".tellback/scenarios.toml").write_text("""[[scenario]]
file="test.cjs"
scenario="sum"
title="Add numbers"
who="caller"
where="."
starts="Add {a} and {b}"
wish="find the sum"
[[scenario.tests]]
name="sum"
title="Adding two numbers"
kind="works"
ends="The total is {total}"
""")
    (calc / "add.cjs").write_text("exports.sum = (a,b) => a+b;")
    (calc / "test.cjs").write_text("""
const test=process.argv[2], args={a:4,b:7};
const start=performance.now();
const total=require("./add.cjs").sum(args.a,args.b);
const took=(performance.now()-start)/1000;
const call={n:0,parent:null,file:"add.cjs",fn:"sum",line:1,at:0,took,args,
    result:{status:"done",total},was:{},now:{},gaps:["Branch detail unavailable"],ran:[],saw:{},log:[]};
const result=total===11?"passed":"failed";
console.log("::tellback:: "+JSON.stringify({done:{test,took,result,why:"",calls:[call]}}))
""")
    live = Live(calc, lambda *_: None)
    assert live.known() == ["test.cjs::sum"]
    assert not live.play(live.known())
    assert routes(live)[0]["ends"] == "The total is 11"
    (calc / "add.cjs").write_text("exports.sum = (a,b) => a-b;")
    live.allowed = True
    live.again()
    live.again()
    assert routes(live)[0]["ends"] == "The total is -3"
    assert routes(live)[0]["result"] == "failed"

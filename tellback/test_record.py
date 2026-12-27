"""The two recorders: what they see, and what they keep out."""

import json
import os
import subprocess
import sys
from pathlib import Path

from tellback.data import Data
from tellback.record import MARK, Recorder
from tellback.test_support import ROOT

WAITING = """
import asyncio, subprocess, sys

def price(name, token):
    return 2

async def ask(name):
    await asyncio.sleep(0.001)
    return price(name, "a-long-secret")

async def both():
    return await asyncio.gather(ask("tea"), ask("tea"))

def elsewhere():
    return subprocess.run([sys.executable, "-c", "import other"]).returncode
"""
USE = """
import asyncio
from waiting import both, elsewhere

def test_both():
    assert asyncio.run(both()) == [2, 2]

def test_elsewhere():
    assert elsewhere() == 0
"""


def runs_of(module: str, folder: Path, *tests: str) -> dict[str, Data]:
    """What a recorder sends for these tests, by the name of the test."""
    command = [sys.executable, "-m", f"tellback.{module}", ".", *tests]
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    done = subprocess.run(command, cwd=folder, env=env, capture_output=True, text=True, check=True)
    lines = [json.loads(x[len(MARK) :]) for x in done.stdout.splitlines() if x.startswith(MARK)]
    runs = [x.get("done") or x.get("reached") for x in lines]
    return {run["test"].split("::")[1]: run for run in runs if run}


def test_the_recorder_follows_tasks_and_keeps_no_secret(tmp_path: Path) -> None:
    (tmp_path / "waiting.py").write_text(WAITING, "utf-8")
    (tmp_path / "other.py").write_text("print(1)", "utf-8")
    (tmp_path / "test_waiting.py").write_text(USE, "utf-8")
    runs = runs_of("record", tmp_path, "test_waiting.py")
    calls = runs["test_both"]["calls"]
    assert [(c["fn"], c["parent"], c["result"]) for c in calls] == [
        ("both", None, [2, 2]),
        ("ask", 0, 2),
        ("ask", 0, 2),
        ("price", 1, 2),
        ("price", 2, 2),
    ]
    assert calls[3]["args"] == {"name": "tea", "token": "[redacted]"}
    assert runs["test_elsewhere"]["calls"][0]["gaps"]
    reached = runs_of("reach", tmp_path, "test_waiting.py")["test_elsewhere"]
    assert reached["elsewhere"] == {"other.py": [1, 1]}  # seen in the program that it started


def test_a_secret_inside_a_message_is_hidden_everywhere(tmp_path: Path) -> None:
    recorder = Recorder(tmp_path)
    kept = recorder.taken.plain(
        {
            "headers": {"Authorization": "Bearer my-canary-1"},
            "sent": '{"access_token": "my-canary-2"}',
            "later": "it said my-canary-2",
        }
    )
    assert "canary" not in json.dumps(recorder.taken.hidden(kept))

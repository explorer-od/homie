"""Tellback on this project itself, and its recorder on tasks and on other programs."""

import http.client
import json
import os
import subprocess
import sys
import threading
from http import HTTPStatus
from pathlib import Path

from tellback.record import MARK
from tellback.serve import ADDRESS, Server

ROOT = Path(__file__).resolve().parents[1]
SHOP = """
import asyncio, subprocess, sys

def price(name, token):
    if name == "tea":
        return 2
    raise KeyError(name)

async def ask(name):
    await asyncio.sleep(0.001)
    return price(name, "a-long-secret")

async def both():
    return await asyncio.gather(ask("tea"), ask("tea"))

def elsewhere():
    return subprocess.run([sys.executable, "-c", "print(1)"], capture_output=True).returncode
"""
USE = """
import asyncio
from shop import both, elsewhere

def test_both():
    assert asyncio.run(both()) == [2, 2]

def test_elsewhere():
    assert elsewhere() == 0
"""


def recorded(project: Path, *tests: str) -> dict[str, dict]:
    """What the recorder sends for these tests, by the name of the test."""
    command = [sys.executable, "-m", "tellback.record", ".", *tests]
    env = {**os.environ, "PYTHONPATH": f"{ROOT}{os.pathsep}{os.environ.get('PYTHONPATH', '')}"}
    done = subprocess.run(command, cwd=project, env=env, capture_output=True, text=True, check=True)
    lines = (x.removeprefix(MARK) for x in done.stdout.splitlines() if x.startswith(MARK))
    runs = [x["done"] for x in map(json.loads, lines) if "done" in x]
    return {run["test"].split("::")[1]: run for run in runs}


def test_the_recorder_follows_tasks_and_says_what_it_cannot_see(tmp_path: Path) -> None:
    (tmp_path / ".tellback").mkdir()
    (tmp_path / ".tellback/types.toml").write_text('[capture]\nstrings=["name"]\n')
    (tmp_path / "shop.py").write_text(SHOP, "utf-8")
    (tmp_path / "test_shop.py").write_text(USE, "utf-8")
    runs = recorded(tmp_path, "test_shop.py")
    calls = runs["test_both"]["calls"]
    assert [(c["fn"], c["parent"], c["result"]) for c in calls] == [
        ("both", None, [2, 2]),
        ("ask", 0, 2),
        ("ask", 0, 2),
        ("price", 1, 2),
        ("price", 2, 2),
    ]
    assert calls[3]["args"] == {"name": "tea", "token": "a-lo…"}
    assert runs["test_elsewhere"]["calls"][0]["gaps"]


def test_only_the_page_on_this_computer_can_play_tests() -> None:
    server = Server(ROOT, 0, "")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    here = f"{ADDRESS}:{server.server_port}"
    own = {"Origin": f"http://{here}", "X-Tellback": "1"}

    def ask(way: str, path: str, body: str = "", **more: str) -> int:
        line = http.client.HTTPConnection(here)
        line.request(way, path, body, {k.replace("_", "-"): v for k, v in more.items()})
        return line.getresponse().status

    known = json.dumps({"scenario": server.live.story.scenarios()[0]})
    assert ask("GET", "/") == HTTPStatus.OK
    assert ask("GET", "/", Host="somewhere.example") == HTTPStatus.FORBIDDEN
    assert ask("POST", "/run", known) == HTTPStatus.FORBIDDEN
    assert (
        ask("POST", "/run", known, Origin="http://somewhere.example", X_Tellback="1")
        == HTTPStatus.FORBIDDEN
    )
    assert ask("POST", "/run", json.dumps({"test": "x; echo"}), **own) == HTTPStatus.NOT_FOUND
    assert ask("POST", "/run", "nonsense", **own) == HTTPStatus.BAD_REQUEST
    server.shutdown()

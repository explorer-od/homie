"""Tellback on this project itself, and its recorder on tasks and on other programs."""

import http.client
import json
import os
import subprocess
import sys
import threading
from http import HTTPStatus
from pathlib import Path

import pytest

from tellback.record import MARK, SHOWN
from tellback.serve import ADDRESS, Server
from tellback.story import Story, labels

ROOT = Path(__file__).resolve().parents[1]
SHAMPOO = "harness/app/test_shampoo_is_over.py"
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


def tellback(*words: str, cache: Path) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "XDG_CACHE_HOME": str(cache)}
    command = [sys.executable, "-m", "tellback", *words]
    return subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, check=False)


def recorded(project: Path, *tests: str) -> dict[str, dict]:
    """What the recorder sends for these tests, by the name of the test."""
    command = [sys.executable, "-m", "tellback.record", ".", *tests]
    env = {**os.environ, "PYTHONPATH": f"{ROOT}{os.pathsep}{os.environ.get('PYTHONPATH', '')}"}
    done = subprocess.run(command, cwd=project, env=env, capture_output=True, text=True, check=True)
    lines = (x.removeprefix(MARK) for x in done.stdout.splitlines() if x.startswith(MARK))
    runs = [x["done"] for x in map(json.loads, lines) if "done" in x]
    return {run["test"].split("::")[1]: run for run in runs}


@pytest.fixture(scope="module")
def page(tmp_path_factory: pytest.TempPathFactory) -> dict:
    """What the exported page holds, after a real run of every scenario."""
    folder = tmp_path_factory.mktemp("page")
    done = tellback("export", str(folder / "page.html"), cache=folder)
    assert done.returncode == 0, done.stdout + done.stderr
    text = (folder / "page.html").read_text("utf-8")
    return json.loads(text.partition('id="data">')[2].partition("</script>")[0])


def test_every_route_passes_and_fits_its_label(page: dict) -> None:
    routes = page["scenarios"][0]["routes"]
    assert [(r["kind"], r["result"]) for r in routes] == [
        ("works", "passed"),
        ("breaks", "passed"),
        ("breaks", "passed"),
        ("refused", "passed"),
        ("refused", "passed"),
        ("again", "passed"),
    ]
    assert all("isn't built, but it ran" in problem for problem in page["problems"])


def test_the_good_route_goes_from_the_door_to_the_disk_and_back(page: dict) -> None:
    good, full = page["scenarios"][0]["routes"][:2]
    names = [page["stations"][x["station"]]["name"] for x in good["steps"]]
    assert names[:5] == ["Front door", "Web server", "Runtime", "Planner", "Gate"]
    assert names[-1] == "Delivery"
    assert any(x["keeps"] == "saves" and x["carried"].startswith("Shampoo") for x in good["steps"])
    assert "Added Shampoo" in good["ends"]
    assert [x["no"] for x in full["steps"] if "raised" in x] == ["6", "6.1", "6.2"]


def test_no_key_of_the_test_home_is_on_the_page(page: dict) -> None:
    keys = [r["steps"][0]["got"]["token"] for r in page["scenarios"][0]["routes"]]
    assert all(len(key.removesuffix("…")) == SHOWN for key in keys)


def test_a_label_that_does_not_fit_is_a_problem() -> None:
    story = Story(ROOT)
    test = {"id": f"{SHAMPOO}::test_x"}
    story.judge("works", test, {"gave": {"status": "failed"}}, [], "passed")
    story.judge("fine", test, {"gave": {"status": "done"}}, [], "passed")
    assert "labelled “works”, but the run ended with failed" in story.problems[0]
    assert "there is no kind “fine”" in story.problems[1]
    assert labels("It works.\n\nKind: works\nEnds: Done")["ends"] == "Done"


def test_the_recorder_follows_tasks_and_says_what_it_cannot_see(tmp_path: Path) -> None:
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

    known = json.dumps({"scenario": SHAMPOO})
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

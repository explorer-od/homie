"""Tellback on this project itself, and its recorder on tasks and on other programs."""

import http.client
import json
import os
import shutil
import subprocess
import sys
import threading
from http import HTTPStatus
from pathlib import Path

import pytest

from tellback.data import held
from tellback.reader import git
from tellback.record import MARK, SHOWN
from tellback.serve import ADDRESS, Server
from tellback.story import Story, labels

ROOT = Path(__file__).resolve().parents[1]
TEST = Path(__file__)
REQUEST = "contracts/schemas/homie.request.1.schema.json"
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


def held_by(file: Path) -> dict:
    """The data inside a saved page."""
    return json.loads(file.read_text("utf-8").partition('id="data">')[2].partition("</script>")[0])


@pytest.fixture(scope="module")
def page(tmp_path_factory: pytest.TempPathFactory) -> dict:
    """What the exported page holds, after a real run of every scenario."""
    folder = tmp_path_factory.mktemp("page")
    done = tellback("export", str(folder / "page.html"), cache=folder)
    assert done.returncode == 0, done.stdout + done.stderr
    return held_by(folder / "page.html")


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


def test_the_page_names_nothing_of_this_project(page: dict) -> None:
    """What stands on the page about the project can only come from the project."""
    here = Path(__file__).parent
    files = [f for f in here.iterdir() if f.suffix in {".py", ".html", ".toml"} and f != TEST]
    own = "\n".join(f.read_text("utf-8") for f in files).lower()
    scenario = page["scenarios"][0]
    words = [page["name"], *page["contracts"], scenario["title"], scenario["who"], scenario["wish"]]
    words += [r["title"] for r in scenario["routes"]]
    words += [s for s in page["stations"] if "/" in s]
    words += [a["means"] for a in page["areas"].values()]
    others = {k: s for k, s in page["stations"].items() if not k.startswith("tellback")}
    words += [s["job"] for s in others.values() if s["job"]]
    assert [w for w in words if w.lower() in own] == []


def test_the_page_follows_the_project_without_any_other_change(tmp_path: Path) -> None:
    copy = tmp_path / "copy"
    for path in git(ROOT, "ls-files", "-z", "-co", "--exclude-standard").split("\0"):
        if path and (ROOT / path).is_file():
            (copy / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / path, copy / path)
    git(copy, "init", "-q")
    for file, was, now in (
        ("harness/gate/SPEC.md", "| Name | Gate |", "| Name | Doorkeeper |"),
        (SHAMPOO, "Shampoo", "Milk"),
        (REQUEST, "Words captured while the talk control was held.", "What was said."),
    ):
        text = (copy / file).read_text("utf-8")
        assert was in text
        (copy / file).write_text(text.replace(was, now), "utf-8")
    done = tellback("export", str(tmp_path / "page.html"), "--project", str(copy), cache=tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    told = held_by(tmp_path / "page.html")
    good = told["scenarios"][0]["routes"][0]
    assert "Added Milk to the list" in good["ends"]
    assert "Doorkeeper" in [told["stations"][x["station"]]["name"] for x in good["steps"]]
    message = next(x["in"] for x in good["steps"] if x["in"]["contract"])
    assert [h["says"] for h in message["held"] if h["name"] == "text"] == ["What was said."]
    assert "Shampoo" not in json.dumps(told["scenarios"])


def test_every_check_of_a_test_is_shown_with_the_step_it_proves(page: dict) -> None:
    good = page["scenarios"][0]["routes"][0]
    said, kept = good["proof"]["checks"]
    assert said["expected"] == said["actual"]
    assert said["answer"]
    assert (kept["actual"], good["steps"][kept["steps"][0] - 1]["keeps"]) == (
        "['Shampoo']",
        "saves",
    )


def test_a_message_is_held_against_its_contract(page: dict) -> None:
    contract = next(c for c in page["contracts"].values() if c["type"] == "Request")
    good = {"format": contract["format"], "request_id": "b", "text": "Hi", "held": True}
    assert [h["name"] for h in held(contract, good) if h["bad"]] == []
    assert [h["name"] for h in held(contract, {**good, "text": "", "held": False}) if h["bad"]] == [
        "text",
        "held",
    ]


def test_a_failure_that_nobody_logged_is_a_warning(page: dict) -> None:
    assert any("The disk is full" in w and "no log line" in w for w in page["warnings"])


def test_a_private_word_in_the_log_is_a_warning() -> None:
    logs = Story(ROOT).logs
    step = {"n": 1, "no": "1", "depth": 0, "at": 0, "by": None, "keeps": "", "code": "x"}
    line = {"kind": "log", "step": 1, "at": 1, "what": "INFO heard Shampoo is over"}
    logs.watched("Way", [{**step, "got": {"text": "Shampoo is over"}}], [line])
    assert logs.warnings == ["Way: a log line at step 1 holds a private value"]
    assert line["private"]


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

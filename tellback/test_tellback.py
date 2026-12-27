"""Tellback on a small shop that has nothing to do with the project around it."""

import http.client
import json
import os
import subprocess
import sys
import threading
from collections.abc import Callable
from http import HTTPStatus
from pathlib import Path

import pytest

from tellback.live import Live
from tellback.page import page
from tellback.reader import git
from tellback.record import MARK, Recorder
from tellback.serve import ADDRESS, Server
from tellback.truth import body, made_up

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    ".tellback/languages.toml": """
[python]
files = [".py"]
record = "python -m tellback.record . {tests}"
reach = "python -m tellback.reach . {tests}"
test = "python -m pytest -x -q -p no:cacheprovider --tb=no {tests}"
suite = ["test_shop.py"]
""",
    ".tellback/types.toml": """
[saves]
files = ["shop.py"]
names = ["keep"]
[claims]
made_by = ["keep"]
value = "tea"
changed = ["done"]
unchanged = ["failed"]
[kinds.works]
status = ["done"]
means = "Sold"
[kinds.breaks]
status = ["failed"]
means = "Not sold"
""",
    "prices.json": '{"tea": 2}',
    "shop.py": '''
"""Sells tea."""
import json
from pathlib import Path

SOLD = []
MAX_CUPS = 5


def keep(tea):
    """Write down what was sold."""
    SOLD.append(tea)


def sell(cups):
    """Sell some cups of tea."""
    if cups > MAX_CUPS:
        return {"status": "failed", "total": 0}
    if cups < 0:
        raise ValueError("no such number of cups")
    keep(cups)
    return {"status": "done", "total": cups * json.loads(Path("prices.json").read_text())["tea"]}


def sold():
    """Say what was sold."""
    return list(SOLD)
''',
    "test_shop.py": '''
"""Somebody buys tea.

Scenario: tea
Who: a guest
Where: .
Starts: Orders {cups} cups
Wish: drink something warm
"""
from shop import SOLD, sell, sold


def test_too_many():
    """More than the pot holds.

    Kind: breaks
    Ends: Pays {total}
    """
    SOLD.clear()
    assert sell(9)["status"] == "failed"
    assert sold() == []


def test_two():
    """Two cups.

    Kind: works
    Ends: Pays {total}
    """
    SOLD.clear()
    assert sell(2)["total"] == 4
    assert sold() == [2]
''',
}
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


@pytest.fixture
def shop(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The shop, as a project of its own that ignores nothing."""
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.delenv("PYTHONDONTWRITEBYTECODE", raising=False)
    root = tmp_path / "shop"
    for name, text in FILES.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text.lstrip(), "utf-8")
    git(root, "init", "-q")
    return root


def quiet(*_: object) -> None:
    """Hear nothing."""


def change(file: Path, was: str, now: str) -> None:
    text = file.read_text("utf-8")
    assert was in text
    file.write_text(text.replace(was, now), "utf-8")


def routes(live: Live) -> list[dict]:
    return live.news()["scenarios"][0]["routes"]


def played(root: Path, tell: Callable = quiet) -> Live:
    live = Live(root, tell)
    assert live.play(live.known()) == ""
    return live


def tellback(*words: str, at: Path) -> subprocess.CompletedProcess[str]:
    command = [sys.executable, "-m", "tellback", *words, "--project", str(at)]
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)


def runs_of(module: str, folder: Path, *tests: str) -> dict[str, dict]:
    """What a recorder sends for these tests, by the name of the test."""
    command = [sys.executable, "-m", f"tellback.{module}", ".", *tests]
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    done = subprocess.run(command, cwd=folder, env=env, capture_output=True, text=True, check=True)
    lines = [json.loads(x[len(MARK) :]) for x in done.stdout.splitlines() if x.startswith(MARK)]
    runs = [x.get("done") or x.get("reached") for x in lines]
    return {run["test"].split("::")[1]: run for run in runs if run}


# ---- results hold only as long as what they used


def test_each_route_shows_its_own_values(shop: Path) -> None:
    many, two = routes(played(shop))
    assert (two["starts"], two["ends"]) == ("Orders 2 cups", "Pays 4")
    assert (many["starts"], many["ends"]) == ("Orders 9 cups", "Pays 0")


def test_a_run_is_old_as_soon_as_a_file_that_it_opened_changes(shop: Path) -> None:
    live = played(shop)
    assert not any(r["old"] for r in routes(Live(shop, quiet)))
    (shop / "prices.json").write_text('{"tea": 3}', "utf-8")
    many, two = routes(Live(shop, quiet))
    assert two["old"]
    assert two["steps"] == []
    assert not many["old"]  # it never looked at a price
    live.allowed = True
    assert live.again() == "prices.json changed."
    assert [r["old"] for r in routes(live)] == [False, True]
    assert "1 failed" in str(live.again())  # nothing changed any more, so it runs
    assert routes(live)[1]["result"] == "failed"


def test_what_a_run_did_not_use_leaves_it_as_it_was(shop: Path) -> None:
    live = played(shop)
    (shop / "notes.md").write_text("A note", "utf-8")
    change(shop / "shop.py", '"""Sell some cups of tea."""', '"""Sell tea."""')
    assert not any(r["old"] for r in routes(Live(shop, quiet)))
    assert live.again()
    assert live.again() == "notes.md and 1 more changed. No recorded run uses it."


def test_a_change_while_the_tests_run_throws_their_results_away(shop: Path) -> None:
    def meddle(kind: str, _: dict) -> None:
        if kind == "run":
            (shop / "prices.json").write_text('{"tea": 7}', "utf-8")

    live = Live(shop, meddle)
    assert "prices.json changed while the tests ran" in live.play(live.known())
    assert [t for t in live.runs if "test_two" in t] == []


def test_another_command_to_run_needs_a_new_yes(shop: Path) -> None:
    live = played(shop)
    live.allowed = True
    change(shop / ".tellback/languages.toml", "suite", "# suite\nsuite")
    live.again()
    assert not live.allowed


# ---- nothing looks better than it is


def test_a_failed_test_fails_the_check_and_is_what_the_page_opens_on(shop: Path) -> None:
    change(shop / "shop.py", "cups * json", "3 * json")
    done = tellback("export", str(shop.parent / "page.html"), at=shop)
    assert done.returncode == 1
    told = body((shop.parent / "page.html").read_text("utf-8"))
    assert [f["kind"] for f in told["findings"]] == ["failed", "pretend"]


def test_an_answer_that_does_not_fit_what_is_there_is_found(shop: Path) -> None:
    change(
        shop / "shop.py",
        "    if cups > MAX_CUPS:\n",
        "    if cups > MAX_CUPS:\n        keep(cups)\n",
    )
    change(shop / "test_shop.py", "assert sold() == []", "assert sold() == [9]")
    change(shop / ".tellback/types.toml", "[saves]", "[settings.x]\n[saves]")
    assert [f["says"] for f in played(shop).news()["findings"]] == [
        "It says that nothing was kept, but “9” is there."
    ]


def test_no_labelled_test_is_a_problem(shop: Path) -> None:
    change(shop / "test_shop.py", "Scenario: tea", "")
    done = tellback("check", at=shop)
    assert done.returncode == 1
    assert "No test here plays a scenario yet" in done.stdout


def test_a_value_that_no_run_saw_is_caught(shop: Path) -> None:
    live = played(shop)
    told = body(page(shop, live.news())[0])
    assert made_up(told, live.runs, live.story.types) == []
    told["scenarios"][0]["routes"][1]["steps"][0]["gave"]["total"] = 400
    [found] = made_up(told, live.runs, live.story.types)
    assert "shows “400”, and its run never saw that" in found


def test_a_label_that_holds_a_value_from_the_run_is_a_problem(shop: Path) -> None:
    change(shop / ".tellback/types.toml", "[saves]", '[logs]\nprivate = ["status"]\n[saves]')
    change(shop / "test_shop.py", "Two cups.", "Two cups, done.")
    live = played(shop)
    live.story.tell(list(live.runs.values()))
    assert live.story.problems == []  # what came back isn't what was sent
    change(shop / ".tellback/types.toml", '"status"', '"mood"')
    change(shop / "shop.py", "def sell(cups):", "def sell(cups, mood='cheerful'):")
    change(shop / "test_shop.py", "Two cups, done.", "Two cheerful cups.")
    assert "holds “cheerful”, which comes from the run" in played(shop).news()["problems"][0]


# ---- how well the parts are thought through


def test_a_place_is_proven_only_when_a_test_notices_that_it_broke(shop: Path) -> None:
    live = Live(shop, quiet)
    assert live.news()["health"]["parts"] == {}  # nothing ran, so nothing is known
    assert live.measure_all() == ""

    def states() -> dict[str, str]:
        return {a["id"]: a["state"] for a in live.news()["health"]["parts"]["."]["asks"]}

    assert (states()["full"], states()["wrong"]) == ("tested", "untested")
    live.break_all(["."])
    assert (states()["full"], states()["wrong"]) == ("proven", "untested")
    [place] = [
        p for p in live.news()["health"]["parts"]["."]["places"].values() if "full" in p["asks"]
    ]
    assert place["set"] == {"MAX_CUPS": 5}
    assert place["fault"]["by"] == "test_shop.py::test_too_many"
    change(
        shop / "test_shop.py",
        'assert sell(9)["status"] == "failed"\n    assert sold() == []',
        "sell(9)",
    )
    live = Live(shop, quiet)
    live.measure_all()
    live.measure.all["faults"] = {}
    live.break_all(["."])
    assert states()["full"] == "weak"
    assert "MAX_CUPS" in (shop / "shop.py").read_text("utf-8")  # the project itself is untouched


def test_a_test_that_fails_without_any_fault_notices_nothing(shop: Path) -> None:
    """The copies are no checkout, for example, and a test may need one."""
    change(
        shop / "test_shop.py",
        'assert sell(9)["status"] == "failed"\n',
        'assert sell(9)["status"] == "failed"\n    assert Path(".git").exists()\n',
    )
    change(shop / "test_shop.py", "from shop", "from pathlib import Path\nfrom shop")
    live = Live(shop, quiet)
    live.measure_all()
    live.break_all(["."])
    [full] = [a for a in live.news()["health"]["parts"]["."]["asks"] if a["id"] == "full"]
    assert full["state"] == "tested"


def test_a_person_can_say_why_a_question_does_not_apply(shop: Path) -> None:
    (shop / ".tellback/skips.toml").write_text(
        '["."]\nwrong = "Guests only press buttons"\n', "utf-8"
    )
    live = Live(shop, quiet)
    live.measure_all()
    [wrong] = [a for a in live.news()["health"]["parts"]["."]["asks"] if a["id"] == "wrong"]
    assert (wrong["state"], wrong["why"]) == ("skipped", "Guests only press buttons")


# ---- the two recorders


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
    assert calls[3]["args"] == {"name": "tea", "token": "a-lo…"}
    assert runs["test_elsewhere"]["calls"][0]["gaps"]
    reached = runs_of("reach", tmp_path, "test_waiting.py")["test_elsewhere"]
    assert reached["elsewhere"] == {"other.py": [1, 1]}  # seen in the program that it started


def test_a_secret_inside_a_message_is_cut_everywhere(tmp_path: Path) -> None:
    recorder = Recorder(tmp_path)
    kept = recorder.plain(
        {
            "headers": {"Authorization": "Bearer my-canary-1"},
            "sent": '{"access_token": "my-canary-2"}',
            "later": "it said my-canary-2",
        }
    )
    assert "canary" not in json.dumps(recorder.hidden(kept))


def test_only_the_page_on_this_computer_can_run_something(shop: Path) -> None:
    server = Server(shop, 0, "")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    here = f"{ADDRESS}:{server.server_port}"
    own = {"Origin": f"http://{here}", "X-Tellback": "1"}

    def ask(way: str, path: str, sent: object = "", **more: str) -> int:
        line = http.client.HTTPConnection(here)
        text = sent if isinstance(sent, str) else json.dumps(sent)
        line.request(way, path, text, {k.replace("_", "-"): v for k, v in more.items()})
        return line.getresponse().status

    known = {"scenario": "test_shop.py"}
    assert ask("GET", "/") == HTTPStatus.OK
    assert ask("GET", "/", Host="somewhere.example") == HTTPStatus.FORBIDDEN
    assert ask("POST", "/run", known) == HTTPStatus.FORBIDDEN
    other = {"Origin": "http://somewhere.example", "X-Tellback": "1"}
    assert ask("POST", "/run", known, **other) == HTTPStatus.FORBIDDEN
    assert ask("POST", "/run", {"test": "x; echo"}, **own) == HTTPStatus.NOT_FOUND
    assert ask("POST", "/run", {"break": "x; echo"}, **own) == HTTPStatus.NOT_FOUND
    assert ask("POST", "/run", "nonsense", **own) == HTTPStatus.BAD_REQUEST
    server.shutdown()

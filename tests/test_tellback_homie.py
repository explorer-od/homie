"""Integration checks for Homie's scenario, separate from the portable toolkit."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tellback.record import SHOWN
from tellback.story import Story
from tellback.values import labels

ROOT = Path(__file__).resolve().parents[1]
SHAMPOO = "harness/app/test_shampoo_is_over.py"


def tellback(*words: str, cache: Path) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "XDG_CACHE_HOME": str(cache)}
    command = [sys.executable, "-m", "tellback", *words]
    return subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, check=False)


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


def test_timeout_and_duplicate_evidence(page: dict):
    routes = page["scenarios"][0]["routes"]
    assert "not sure" in routes[2]["ends"]
    assert routes[2]["looks"][0]["returned"] == "Shampoo"
    assert routes[4]["starts"] == "Input missing from this run"
    assert any(x["observation"] == "No new entry" for x in routes[5]["steps"])

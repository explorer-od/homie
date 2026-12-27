"""Every run the page shows, played over the network on homie's web server with its encrypted store.

What is expected stands in `words/promises.json`, each line with the spec or skill file that says it. Nothing here is
taken from a recording. The clock, the AI model and the shop are homie's own stand-ins.
"""

import re

import pytest

from docs.walkthrough.compare import briefly, played
from docs.walkthrough.judge import broken, found, kept
from docs.walkthrough.make.repo import words

PROMISES = [
    pytest.param(run, promise, id=f"{run}-{number}")
    for number, promise in enumerate(words("promises")["promises"])
    for run in promise["runs"]
]
KEPT = [one for one in PROMISES if "gap" not in one.values[1]]
FAULTS = [one for one in PROMISES if "gap" in one.values[1]]
HOMES = {"runs/other-home": {"neighbour-home"}, "runs/erase-home": {"neighbour-home"}}
SAID = re.compile(r"\b(shampoo|साखर|चाय|soap|rice|dal|milk|geyser|diary)\b", re.IGNORECASE)
ROUTES = sorted({run for one in PROMISES if (run := one.values[0]).startswith("routes/")})


def flat(seen: dict[str, dict[str, dict]]) -> dict[str, dict]:
    return {f"{group}/{name}": run for group, runs in seen.items() for name, run in runs.items()}


@pytest.fixture(scope="module")
def real() -> dict[str, dict]:
    return flat(played(server=True))


@pytest.fixture(scope="module")
def shown() -> dict[str, dict]:
    return flat(played())


@pytest.mark.parametrize(("run", "promise"), KEPT)
def test_wlk11_homie_does_what_its_specs_say(real: dict, run: str, promise: dict):
    now = briefly(run, real[run])
    assert "broken" not in now, now
    assert kept(promise, now), broken(promise, now)


@pytest.mark.parametrize(("run", "promise"), FAULTS)
def test_wlk11_a_known_fault_is_still_there(real: dict, run: str, promise: dict):
    """Fails on the day the fault is repaired. Then take its `gap` and `today` out of the promise."""
    now = briefly(run, real[run])
    assert not kept(promise, now), f"repaired: {promise['says']}"
    assert found(promise, now) == promise["today"]


@pytest.mark.parametrize("run", ROUTES)
def test_wlk11_a_message_gets_exactly_one_answer(real: dict, run: str):
    result = real[run]["result"]
    assert len(result.get("sent", ["refused at the door"])) == 1


def test_wlk11_no_run_changes_another_home(real: dict):
    for name, run in real.items():
        homes = {
            change["home"] for change in run.get("changes", []) if change["where"] == "entries"
        }
        assert homes <= HOMES.get(name, {"asha-home"}), name


def test_wlk11_no_log_holds_a_word_that_was_said(real: dict):
    for name, run in real.items():
        rows = [c["row"]["detail"] for c in run.get("changes", []) if c["where"] == "log"]
        assert not SAID.search(" ".join([*rows, *run.get("developer_log", [])])), name


def test_wlk10_every_run_has_a_promise_and_every_promise_a_run(real: dict):
    assert {one.values[0] for one in PROMISES} == set(real)


def test_wlk12_the_page_shows_what_the_real_server_did(real: dict, shown: dict):
    def seen(name: str, run: dict) -> dict:
        one = briefly(name, run)
        answers = [{k: v for k, v in a.items() if k != "error"} for a in one["answers"]]
        return {"answers": answers, "stored": one["stored"], "noted": one["noted"]}

    for name, run in real.items():
        assert seen(name, run) == seen(name, shown[name]), name

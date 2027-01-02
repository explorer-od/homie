"""Tellback on the small shop: what still holds, what is found, and what is proven."""

import http.client
import json
import os
import subprocess
import sys
import threading
from http import HTTPStatus
from pathlib import Path

import pytest

from tellback.data import Data
from tellback.live import Live
from tellback.page import page
from tellback.serve import ADDRESS, Server
from tellback.test_support import change, played, quiet, routes, tellback
from tellback.truth import body, leaks, made_up

ROOT = Path(__file__).resolve().parents[1]
# ---- results hold only as long as what they used


def test_each_route_shows_its_own_values(shop: Path) -> None:
    many, two = routes(played(shop))
    assert (two["starts"], two["ends"]) == ("cups 2", "status done, total 4")
    assert (many["starts"], many["ends"]) == ("cups 9", "status failed, total 0")


def test_tel2_a_run_is_old_as_soon_as_a_file_that_it_opened_changes(shop: Path) -> None:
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


def test_tel2_a_change_while_the_tests_run_throws_their_results_away(shop: Path) -> None:
    def meddle(kind: str, _: Data) -> None:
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
    assert [f["kind"] for f in told["findings"]] == ["failed"]


def test_an_answer_that_does_not_fit_what_is_there_is_found(shop: Path) -> None:
    change(
        shop / "shop.py",
        "    if cups > MAX_CUPS:\n",
        "    if cups > MAX_CUPS:\n        keep(cups)\n",
    )
    change(shop / "test_shop.py", "assert sold() == []", "assert sold() == [9]")
    assert [f["says"] for f in played(shop).news()["findings"]] == [
        "It says that nothing was kept, but “9” is there."
    ]


def test_no_labelled_test_is_a_problem(shop: Path) -> None:
    change(shop / "test_shop.py", "Scenario: tea", "")
    done = tellback("check", at=shop)
    assert done.returncode == 1
    assert "No test here plays a scenario yet" in done.stdout


def test_tel1_a_value_that_no_run_saw_is_caught(shop: Path) -> None:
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


def test_somebodys_own_words_go_through_the_real_code(shop: Path) -> None:
    change(
        shop / ".tellback/types.toml",
        "[kinds.works]",
        "[kinds.typed]\ntyped = true\nmeans = 'x'\n[kinds.works]",
    )
    change(shop / "test_shop.py", "    Kind: works", "    Kind: typed")
    change(shop / "test_shop.py", "from shop", "import os\nfrom shop")
    change(
        shop / "test_shop.py",
        'sell(2)["total"] == 4\n    assert sold() == [2]',
        'sell(len(os.environ["TELLBACK_SAY"]))',
    )
    live = Live(shop, quiet)
    [test] = [t for t in live.known() if live.story.typed(t)]
    assert live.play([test], "tea") == ""
    assert routes(live)[0]["starts"] == "cups 3"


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


def test_tel5_only_the_page_on_this_computer_can_run_something(shop: Path) -> None:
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
    assert (
        ask("POST", "/run", {"test": known["scenario"], "say": "x"}, **own) == HTTPStatus.NOT_FOUND
    )
    assert ask("POST", "/run", "nonsense", **own) == HTTPStatus.BAD_REQUEST
    server.shutdown()


def test_tel4_a_page_that_holds_a_key_is_not_saved(
    shop: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    told = body(page(shop, played(shop).news())[0])
    assert leaks(told) == []
    step = told["scenarios"][0]["routes"][1]["steps"][0]
    step["got"] = {"access_token": "canary-in-a-token"}
    assert leaks(told) == ["The page holds what looks like a key: access_token"]
    step["got"] = {"tea": "canary-in-a-setting"}
    monkeypatch.setenv("SHOP_API_KEY", "canary-in-a-setting")
    assert leaks(told) == ["The page holds what looks like a key: SHOP_API_KEY"]


def test_tel3_nothing_may_take_the_place_of_something_real(shop: Path) -> None:
    change(shop / "test_shop.py", "def test_two():", "def test_two(monkeypatch):")
    assert played(shop).news()["problems"] == [
        (
            "test_shop.py:18: “monkeypatch” takes the place of something real. "
            "Play the scenario without it, or leave it out"
        )
    ]


def test_the_log_is_what_the_program_wrote_and_nothing_else(shop: Path) -> None:
    assert [r["log"] for r in routes(played(shop))] == [[], []]
    change(shop / "shop.py", "    keep(cups)\n", "    print('sold', cups)\n    keep(cups)\n")
    many, two = routes(played(shop))
    assert many["log"] == []
    assert [x["what"] for x in two["log"]] == ["sold 2"]


def test_calls_in_many_threads_at_once_are_all_kept(tmp_path: Path) -> None:
    (tmp_path / "shop.py").write_text("def one(n):\n    return {'n': n, 'more': [n] * 20}\n")
    (tmp_path / "test_shop.py").write_text(
        "from concurrent.futures import ThreadPoolExecutor\nfrom shop import one\n\n\n"
        "def test_many():\n    with ThreadPoolExecutor(8) as many:\n"
        "        assert len(list(many.map(one, range(300)))) == 300\n"
    )
    where = os.environ | {"PYTHONPATH": str(Path(__file__).parents[1])}
    told = subprocess.run(
        [sys.executable, "-m", "tellback.record", str(tmp_path), "test_shop.py"],
        cwd=tmp_path, env=where, capture_output=True, text=True, check=True,
    ).stdout  # fmt: skip
    done = next(json.loads(x.split(" ", 1)[1]) for x in told.splitlines() if '"done"' in x)["done"]
    assert sorted(c["result"]["n"] for c in done["calls"]) == list(range(300))


@pytest.mark.parametrize(
    ("state", "conflict"),
    [
        ("Not built", True),
        ("Built. One output is not built", False),
        ("Built (an optional renderer is not built yet)", False),
    ],
)
def test_tel1_only_a_parts_own_unbuilt_status_conflicts_with_a_real_run(
    shop: Path, state: str, *, conflict: bool
) -> None:
    (shop / "SPEC.md").write_text(f"| State | {state} |\n", encoding="utf-8")
    expected = ["SPEC.md says that this part isn't built, but it ran"] if conflict else []
    assert played(shop).news()["problems"] == expected


def test_tel1_an_unbuilt_part_that_actually_ran_still_reports_its_document(shop: Path) -> None:
    (shop / "SPEC.md").write_text("| State | Designed, not built |\n", encoding="utf-8")
    assert played(shop).news()["problems"] == [
        "SPEC.md says that this part isn't built, but it ran"
    ]

"""The live page: who may open it, what it can start, and how news reaches it."""

import http.client
import json
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from tellback import live, serve
from tellback.data import Data
from tellback.reader import git
from tellback.rerun import said
from tellback.serve import ADDRESS, Comparison, Server
from tellback.test_support import change

SOON = 20.0


class Page:
    """An open page in a browser: it hears news, and asks for things."""

    def __init__(self, server: Server) -> None:
        self.here = f"{ADDRESS}:{server.server_port}"
        self.asked = False
        self.line = http.client.HTTPConnection(self.here, timeout=SOON)
        self.line.request("GET", "/events")
        self.news = self.line.getresponse()

    def ask(self, asked: Data) -> int:
        """What the page's own buttons send."""
        self.asked = True
        line = http.client.HTTPConnection(self.here, timeout=SOON)
        own = {"Origin": f"http://{self.here}", "X-Tellback": "1"}
        line.request("POST", "/run", json.dumps(asked), own)
        return line.getresponse().status

    def finished(self, begins: str) -> str:
        """How a run ended, once it says what it should begin with."""
        while not (says := str(self.hear("done")["says"])).startswith(begins):
            pass
        return says

    def hear(self, wanted: str) -> Data:
        """The next news of this kind.

        Once something was asked, news of a file that changed meanwhile is no answer to it.
        """
        while True:
            line = self.news.readline().decode()
            if line == f"event: {wanted}\n":
                told: Data = json.loads(self.news.readline().decode().removeprefix("data: "))
                if wanted == "done" and self.asked and " changed." in told["says"]:
                    continue
                return told


@pytest.fixture
def served(shop: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[[], Server]]:
    """Starts the live page of the shop, and stops it at the end."""
    monkeypatch.setattr(serve, "EVERY", 0.05)
    running: list[Server] = []

    def given() -> Server:
        server = Server(shop, 0, "")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        running.append(server)
        return server

    yield given
    for one in running:
        one.shutdown()
        one.server_close()


def test_a_button_runs_the_tests_and_the_page_hears_how_they_went(
    served: Callable[[], Server],
) -> None:
    page = Page(served())
    assert page.ask({"scenario": "test_shop.py"}) == http.HTTPStatus.ACCEPTED
    assert page.hear("run")["says"] == "Running 1 of 2: More than the pot holds"
    assert "scenarios" in json.dumps(page.hear("story"))
    assert page.hear("done") == {"says": ""}


def test_each_button_does_what_it_says(shop: Path, served: Callable[[], Server]) -> None:
    server = served()
    page = Page(server)
    assert page.ask({"measure": True}) == http.HTTPStatus.ACCEPTED
    assert page.hear("done") == {"says": ""}
    assert page.ask({"break": "."}) == http.HTTPStatus.ACCEPTED
    assert page.hear("run")["says"].startswith("Broke place 1 of ")
    assert page.hear("done") == {"says": ""}
    assert page.ask({"test": "test_shop.py::test_two", "say": "tea"}) == http.HTTPStatus.NOT_FOUND
    assert page.ask({"test": "test_shop.py::test_two"}) == http.HTTPStatus.ACCEPTED
    assert page.hear("done") == {"says": ""}
    assert list(server.live.runs) == ["test_shop.py::test_two"]
    assert (shop / "shop.py").is_file()


def test_somebodys_own_words_are_played(shop: Path, served: Callable[[], Server]) -> None:
    kind = "[kinds.typed]\ntyped = true\nmeans = 'x'\n[kinds.works]"
    change(shop / ".tellback/types.toml", "[kinds.works]", kind)
    change(shop / "test_shop.py", "    Kind: works", "    Kind: typed")
    server = served()
    page = Page(server)
    test = "test_shop.py::test_two"
    assert page.ask({"test": test, "say": " "}) == http.HTTPStatus.NOT_FOUND
    assert page.ask({"test": test, "say": "tea\n\x07"}) == http.HTTPStatus.NOT_FOUND
    assert page.ask({"test": test, "say": "tea"}) == http.HTTPStatus.ACCEPTED
    assert page.hear("done") == {"says": ""}


def test_only_one_run_at_a_time(served: Callable[[], Server]) -> None:
    server = served()
    page = Page(server)
    with server.live.playing:
        assert page.ask({"scenario": "test_shop.py"}) == http.HTTPStatus.CONFLICT
        time.sleep(3 * serve.EVERY)  # meanwhile nobody looks for changed files


def test_a_name_that_is_not_there_is_said_so(served: Callable[[], Server]) -> None:
    line = http.client.HTTPConnection(Page(served()).here, timeout=SOON)
    line.request("GET", "/secrets")
    assert line.getresponse().status == http.HTTPStatus.NOT_FOUND


@pytest.mark.parametrize(("path", "size"), [("/walk", "2"), ("/run", "two"), ("/run", "99999")])
def test_tel5_a_request_that_the_page_never_sends_is_refused(
    served: Callable[[], Server], path: str, size: str
) -> None:
    here = Page(served()).here
    line = http.client.HTTPConnection(here, timeout=SOON)
    own = {"Origin": f"http://{here}", "X-Tellback": "1", "Content-Length": size}
    line.request("POST", path, headers=own)
    assert line.getresponse().status == http.HTTPStatus.NOT_FOUND


def test_a_changed_file_is_news_for_every_open_page(
    shop: Path, served: Callable[[], Server]
) -> None:
    server = served()
    pages = [Page(server), Page(server)]
    (shop / "prices.json").write_text('{"tea": 3}', "utf-8")
    for page in pages:
        assert page.hear("done") == {"says": "prices.json changed."}


def test_a_page_that_closed_gets_no_more_news(
    served: Callable[[], Server], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(serve, "QUIET", 0.05)
    server = served()
    page = Page(server)
    assert page.news.readline() == b": still here\n"
    page.news.close()
    page.line.close()
    until = time.monotonic() + SOON
    while server.listening and time.monotonic() < until:
        server.tell("run", {"says": "x" * 100_000})
        time.sleep(0.05)
    assert not server.listening


def test_review_button_repeats_the_checkout_comparison(
    shop: Path, served: Callable[[], Server]
) -> None:

    git(shop, "add", ".")
    git(
        shop,
        "-c",
        "user.name=Tester",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-qm",
        "base",
        "--allow-empty",
    )
    server = served()
    server.comparison = ("HEAD", None)
    assert server.refresh_review() == "Review updated."
    assert server.report["review"]["evidence"]["head"]["cases"]
    page = Page(server)
    assert page.ask({"review": True}) == http.HTTPStatus.ACCEPTED
    assert page.hear("done")["says"] == "Review updated."


def test_tel5_only_a_listed_branch_can_be_reviewed(
    shop: Path, served: Callable[[], Server]
) -> None:
    git(shop, "checkout", "-q", "-b", "main")
    git(shop, "add", ".")
    who = ("-c", "user.name=a", "-c", "user.email=a@example.org")
    git(shop, *who, "commit", "-qm", "base")
    git(shop, "checkout", "-q", "-b", "dearer")
    change(shop / "prices.json", "2", "3")
    git(shop, *who, "commit", "-qam", "dearer")
    git(shop, "checkout", "-q", "main")
    server = served()
    page = Page(server)
    assert page.ask({"branch": "dearer"}) == http.HTTPStatus.NOT_FOUND
    server.comparison = ("main", None)
    assert page.ask({"branch": "main; echo no"}) == http.HTTPStatus.NOT_FOUND
    assert page.ask({"branch": "dearer", "quick": True}) == http.HTTPStatus.ACCEPTED
    assert page.hear("done")["says"] == "Review updated."
    assert server.report["review"]["name"] == "dearer"
    assert server.report["review"]["walks"]


def test_a_review_that_can_not_run_keeps_the_page_and_says_why(
    served: Callable[[], Server], monkeypatch: pytest.MonkeyPatch
) -> None:
    server = served()
    assert server.refresh_review() == "No comparison selected."

    def broken(_: object) -> None:
        raise ValueError("no such base")

    monkeypatch.setattr(server, "compare", broken)
    server.comparison = ("HEAD", None)
    assert server.refresh_review().startswith("Review stopped (")
    with server.review_lock:
        assert server.refresh_review() == "Review already running."


def test_tel5_listed_tests_are_run_on_both_versions_with_real_results(
    served: Callable[[], Server], shop: Path
) -> None:
    git(shop, "add", ".")
    git(shop, "-c", "user.name=a", "-c", "user.email=a@example.org", "commit", "-qm", "base")
    server = served()
    server.comparison = ("HEAD", None)
    server.refresh_review()
    page = Page(server)
    two = "test_shop.py::test_two"
    change(shop / "prices.json", "2", "3")
    assert page.ask({"run": ["test_shop.py::test_nothing"]}) == http.HTTPStatus.NOT_FOUND
    assert page.ask({"run": [two]}) == http.HTTPStatus.ACCEPTED
    assert page.hear("done")["says"] == "Ran 1 test: the new code failed 1."
    ran = server.report["review"]["ran"][two]
    assert (ran["base"]["status"], ran["head"]["status"]) == ("passed", "failed")


def test_tel5_what_can_not_be_run_is_refused_or_said(
    served: Callable[[], Server], shop: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    git(shop, "add", ".")
    git(shop, "-c", "user.name=a", "-c", "user.email=a@example.org", "commit", "-qm", "base")
    server = served()
    server.comparison = ("HEAD", None)
    server.refresh_review()
    page = Page(server)
    two = "test_shop.py::test_two"
    for asked in ("test_shop.py", [], [4], [two] * 51):
        assert page.ask({"run": asked}) == http.HTTPStatus.NOT_FOUND

    def broken(*_: object, **__: object) -> None:
        raise RuntimeError("no copy")

    monkeypatch.setattr(serve, "rerun", broken)
    assert page.ask({"run": [two]}) == http.HTTPStatus.ACCEPTED
    assert page.hear("done")["says"] == "The tests could not be run (RuntimeError)."


@pytest.mark.parametrize(
    ("ends", "says"),
    [
        (["passed", "passed"], "Ran 2 tests: all passed on the new code."),
        (["passed", "skipped"], "Ran 2 tests: 1 did not run to a pass on the new code."),
    ],
)
def test_what_was_run_is_summed_up_without_calling_a_skip_a_pass(
    ends: list[str], says: str
) -> None:
    ran: Data = {str(n): {"head": {"status": end}} for n, end in enumerate(ends)}
    assert said(ran, list(ran)) == says


def test_tel5_a_test_runs_on_the_commits_that_the_page_names(
    served: Callable[[], Server], shop: Path
) -> None:
    who = ("-c", "user.name=a", "-c", "user.email=a@example.org")
    git(shop, "checkout", "-q", "-b", "main")
    git(shop, "add", ".")
    git(shop, *who, "commit", "-qm", "base")
    git(shop, "checkout", "-q", "-b", "moving")
    (shop / "notes.md").write_text("one", "utf-8")
    git(shop, "add", ".")
    git(shop, *who, "commit", "-qm", "one")
    server = served()
    server.comparison = Comparison("main", None, "moving", quick=True)
    server.refresh_review()
    change(shop / "shop.py", "MAX_CUPS = 5", "MAX_CUPS = 1")
    git(shop, *who, "commit", "-qam", "two")
    page, two = Page(server), "test_shop.py::test_two"
    assert page.ask({"run": [two], "walk": True}) == http.HTTPStatus.ACCEPTED
    assert page.finished("Ran ") == "Ran 1 test: all passed on the new code."


def test_tel2_a_folder_that_changed_since_the_review_is_named_beside_the_result(
    served: Callable[[], Server], shop: Path
) -> None:
    git(shop, "add", ".")
    git(shop, "-c", "user.name=a", "-c", "user.email=a@example.org", "commit", "-qm", "base")
    server = served()
    server.comparison = Comparison("HEAD", quick=True)
    server.refresh_review()
    page, two = Page(server), "test_shop.py::test_two"
    assert page.ask({"run": [two], "walk": True}) == http.HTTPStatus.ACCEPTED
    assert page.finished("Ran ")
    assert not server.report["review"]["ran"][two]["since"]
    change(shop / "prices.json", "2", "3")
    assert page.ask({"run": [two], "walk": True}) == http.HTTPStatus.ACCEPTED
    assert page.finished("Ran ")
    assert server.report["review"]["ran"][two]["since"]


def test_fifty_long_names_fit_in_one_press(served: Callable[[], Server]) -> None:
    page = Page(served())
    names = ["test_shop.py::test_" + "a" * 300] * 50
    line = http.client.HTTPConnection(page.here, timeout=SOON)
    own = {"Origin": f"http://{page.here}", "X-Tellback": "1"}
    line.request("POST", "/run", json.dumps({"measure": True, "run": names}), own)
    assert line.getresponse().status == http.HTTPStatus.ACCEPTED
    page.hear("done")


@pytest.mark.parametrize("reads", ["tellback.live.Story", "tellback.serve.overview"])
def test_tel2_a_file_that_goes_away_while_it_is_read_does_not_end_the_watching(
    shop: Path, served: Callable[[], Server], monkeypatch: pytest.MonkeyPatch, reads: str
) -> None:
    server = served()
    page, gone = Page(server), [True]
    whole = live.Story if reads.endswith("Story") else serve.overview

    def read(*given: Any) -> object:
        if gone:
            gone.clear()
            raise FileNotFoundError("shop.py")
        return whole(*given)

    monkeypatch.setattr(reads, read)
    heard = threading.Thread(target=page.hear, args=("done",), daemon=True)
    heard.start()
    (shop / "prices.json").write_text('{"tea": 3}', "utf-8")
    heard.join(SOON / 4)
    assert not gone
    assert not heard.is_alive()

"""Shows the live page to this computer and to no other, and plays tests when it asks."""

import http.server
import json
import queue
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from typing import NamedTuple, cast, override

from tellback.branches import branches
from tellback.checkout import state
from tellback.data import Data, is_list
from tellback.live import Live
from tellback.overview import overview
from tellback.pack import pack
from tellback.page import page
from tellback.rerun import MOST_RUN, rerun
from tellback.review import Review

ADDRESS, LONGEST, EVERY = "127.0.0.1", 40_000, 1.0
LONGEST_SAID = 200
QUIET = 15.0
"""Seconds without news after which an open page hears that this program is still here."""


type News = queue.Queue[tuple[str, Data]]


class Comparison(NamedTuple):
    """What a live review compares: an old commit, and this folder or another branch."""

    base: str
    extra: Path | None = None
    head: str = ""
    quick: bool = False


def whole(said: tuple[str, Path | None] | Comparison) -> Comparison:
    """A comparison with everything filled in. A pair says only the base and a reviewer's file."""
    return said if isinstance(said, Comparison) else Comparison(said[0], said[1])


class Server(http.server.ThreadingHTTPServer):
    """One live page, for one checkout."""

    daemon_threads = True

    def __init__(self, root: Path, port: int, name: str) -> None:
        super().__init__((ADDRESS, port), Handler)
        self.comparison: tuple[str, Path | None] | Comparison | None = None
        self.report: Data = {}
        self.review_lock = threading.Lock()
        self.listening: set[News] = set()
        self.live = Live(root, self.tell, name=name)
        threading.Thread(target=self.watch, daemon=True).start()

    def refresh_review(self) -> str:
        """Run the server-selected suites, retaining the previous snapshot on error."""
        if not self.comparison:
            return "No comparison selected."
        if not self.review_lock.acquire(blocking=False):
            return "Review already running."
        try:
            self.compare(whole(self.comparison))
        except (RuntimeError, ValueError, OSError, KeyError) as exc:
            return f"Review stopped ({type(exc).__name__}). Showing the previous results."
        finally:
            self.review_lock.release()
        return "Review updated."

    def say(self, says: str) -> None:
        """Tell every open page what is being run."""
        self.tell("run", {"says": says})

    def compare(self, what: Comparison) -> None:
        """Run one comparison, and keep what it says for the page."""
        review = Review(self.live.root, what.base, what.head, self.say)
        try:
            extra = what.extra.resolve() if what.extra else None
            _, result = review.tell(extra, quick=what.quick)
        finally:
            review.close()
        if what.head:
            result["name"] = what.head
        self.report = {"review": result, "interactiveReview": True}

    def tell(self, kind: str, news: Data) -> None:
        """Send news to every page that is open."""
        for one in list(self.listening):
            one.put((kind, news))

    def watch(self) -> None:
        """Look for changed files, again and again."""
        untold: str | None = None
        while True:
            time.sleep(EVERY)
            if self.live.playing.locked() or self.review_lock.locked():
                continue
            # A file can go away while it is read. Then the same news is told at the next look.
            with suppress(OSError):
                if (says := self.live.again()) is not None:
                    untold = says
                if untold is not None:
                    self.tell("story", pack({**overview(self.live), **self.report}))
                    self.tell("done", {"says": untold})
                    untold = None

    def do(self, work: Callable[[], str]) -> None:
        """Run something because the page asked, and send what came out."""
        self.live.allowed = True
        says = work()
        self.tell("story", pack({**overview(self.live), **self.report}))
        self.tell("done", {"says": says})


class Handler(http.server.BaseHTTPRequestHandler):
    """Answers one request from a browser."""

    @property
    def home(self) -> Server:
        """The live page that this request is for."""
        return cast(Server, self.server)

    def here(self) -> bool:
        """Only under this computer's own name, so that no other site can reach it."""
        return self.headers.get("Host", "") in {
            f"{name}:{self.home.server_port}" for name in (ADDRESS, "localhost")
        }

    def do_GET(self) -> None:
        """The page, or the line on which its news arrives."""
        if not self.here():
            self.answer(403, "Only this computer can open this page.")
        elif self.path == "/":
            self.answer(
                200,
                page(
                    self.home.live.root,
                    {**overview(self.home.live), **self.home.report, "live": True},
                )[0],
                "text/html",
            )
        elif self.path == "/events":
            self.stream()
        else:
            self.answer(404, "There is nothing under this name.")

    def do_POST(self) -> None:
        """Play tests. The page can only name tests that are labelled; it never sends a command."""
        origin, size = self.headers.get("Origin", ""), self.headers.get("Content-Length", "0")
        if (
            not self.here()
            or origin != f"http://{self.headers['Host']}"
            or self.headers.get("X-Tellback") != "1"
        ):
            return self.answer(403, "Only the page on this computer can ask for this.")
        if self.path != "/run" or not size.isdecimal() or int(size) > LONGEST:
            return self.answer(404, "There is nothing to run under this name.")
        try:
            asked = json.loads(self.rfile.read(int(size)))
            work = self.wanted(asked)
        except (ValueError, AttributeError):
            return self.answer(400, "This is not a request that the page would send.")
        if not work:
            return self.answer(404, "This project has no labelled test or part with this name.")
        if self.home.live.playing.locked() or self.home.review_lock.locked():
            return self.answer(409, "Another run is still going on.")
        threading.Thread(target=self.home.do, args=(work,), daemon=True).start()
        return self.answer(202, "It runs.")

    def wanted(self, asked: Data) -> Callable[[], str] | None:
        """What the page asks for, as work to do. Every name in it must be one of the project's."""
        live = self.home.live
        if (had := self.home.comparison) and ("branch" in asked or asked.get("review") is True):
            return self.review_of(whole(had), asked)
        if self.home.comparison and "run" in asked:
            return self.tests_of(asked["run"], walk=asked.get("walk") is True)
        if asked.get("measure") is True:
            return live.measure_all
        if (part := str(asked.get("break", ""))) in live.story.stations:
            return lambda: live.break_all([part])
        if "say" in asked:
            said, test = str(asked["say"]).strip(), str(asked.get("test", ""))
            fits = said.isprintable() and 0 < len(said) <= LONGEST_SAID
            typed = fits and test in live.known() and live.story.typed(test)
            return (lambda: live.play([test], said)) if typed else None
        names = {str(asked.get("test", "")).split("[")[0], str(asked.get("scenario", ""))} - {""}
        tests = [t for t in live.known() if names & {t, t.split("::")[0]}]
        return (lambda: live.play(tests)) if tests else None

    def tests_of(self, names: object, *, walk: bool) -> Callable[[], str] | None:
        """Tests that the review lists, to be run again on both versions."""
        review: Data = self.home.report.get("review", {})
        cases = [c for side in ("base", "head") for c in review["evidence"][side]["cases"]]
        listed = {c["id"] for c in cases} | {w["test"] for w in review.get("walks", [])}
        if not is_list(names) or not 0 < len(names) <= MOST_RUN:
            return None
        chosen = [name for name in names if isinstance(name, str) and name in listed]
        if len(chosen) != len(names):
            return None

        at = review["commits"]

        def work() -> str:
            with self.home.review_lock:
                again = Review(self.home.live.root, at["base"], at["head"], self.home.say)
                try:
                    since = state(again.new, again.base) != at["state"]
                    ran, says = rerun(again, chosen, walk=walk)
                except (RuntimeError, ValueError, OSError, KeyError) as exc:
                    return f"The tests could not be run ({type(exc).__name__})."
                finally:
                    again.close()
            review.setdefault("ran", {}).update({k: {**v, "since": since} for k, v in ran.items()})
            return says

        return work

    def review_of(self, had: Comparison, asked: Data) -> Callable[[], str] | None:
        """A review again, or of a branch that the page itself listed."""
        head = str(asked.get("branch", had.head))
        listed = {b["name"] for b in self.home.report.get("review", {}).get("branches", [])}
        listed |= {b["name"] for b in branches(self.home.live.root, had.base, str)}
        if head and head not in listed:
            return None
        wanted = had._replace(head=head, quick=bool(asked.get("quick")))

        def work() -> str:
            self.home.comparison = wanted
            return self.home.refresh_review()

        return work

    def stream(self) -> None:
        """Keep one line open, and write each piece of news to it."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        mine: News = queue.Queue()
        self.home.listening.add(mine)
        try:
            while True:
                try:
                    kind, news = mine.get(timeout=QUIET)
                    self.wfile.write(
                        f"event: {kind}\ndata: {json.dumps(news, ensure_ascii=False)}\n\n".encode()
                    )
                except queue.Empty:
                    self.wfile.write(b": still here\n\n")
                self.wfile.flush()
        except OSError:
            self.home.listening.discard(mine)

    def answer(self, code: int, text: str, kind: str = "text/plain") -> None:
        """Send one whole answer. The page may load nothing from anywhere else."""
        body = text.encode()
        self.send_response(code)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
            "connect-src 'self'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    @override
    def log_message(self, format: str, *args: object) -> None:
        """Say nothing for each request."""

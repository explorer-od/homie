"""Tellback: shows what a codebase does, from its code, its tests and what they really do.

python -m tellback open              a live page on this computer
python -m tellback export FILE.html  one page with recordings, which opens without this program
python -m tellback check             plays every scenario, and fails if anything doesn't fit
python -m tellback health [PART...]  runs all tests, breaks parts on purpose, tells what is proven
python -m tellback review [BASE] [HEAD]   plays the same tests on both, and shows before and after
python -m tellback claims [--run]    which rules the tests say they try, and what their runs show
"""

import argparse
import errno
import sys
import tempfile
import time
import webbrowser
from collections import Counter
from pathlib import Path

from tellback.checkout import known
from tellback.claimed import claims
from tellback.data import Data
from tellback.live import Live
from tellback.overview import overview
from tellback.page import page
from tellback.review import Review, base_of
from tellback.serve import ADDRESS, Comparison, Server
from tellback.shown import shown
from tellback.truth import body, leaks, made_up

ABOUT = (
    "A recording of real runs, made {}. Every value comes from a test that ran then. "
    "Nothing runs here: the live page does that, on your own computer."
)


def say(line: str) -> None:
    """Write a line, at once."""
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def main() -> int:
    """Do what was asked on the command line."""
    ask = argparse.ArgumentParser(
        prog="tellback", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ask.add_argument("do", choices=["open", "export", "check", "health", "review", "claims"])
    ask.add_argument(
        "what",
        nargs="*",
        help="a file for export, parts for health, or a commit for review",
    )
    ask.add_argument("--project", type=Path, default=Path.cwd())
    ask.add_argument("--name", default="", help="what to call the project, if not by its folder")
    ask.add_argument("--port", type=int, default=8790)
    ask.add_argument("--no-browser", action="store_true", help="only print the address")
    ask.add_argument(
        "--extra-tests", type=Path, help="additional trusted test file for the head only"
    )
    ask.add_argument("--interactive", action="store_true", help="serve a rerunnable review locally")
    ask.add_argument("--quick", action="store_true", help="review the walkthroughs, run no suite")
    ask.add_argument("--fresh", action="store_true", help="review: run the old tests again too")
    ask.add_argument("--run", action="store_true", help="play the tests that claim something")
    ask.add_argument("--save", type=Path, help="where review saves its page, instead of showing it")
    said = ask.parse_args()
    root = said.project.resolve()
    if not (root / ".tellback").is_dir():
        ask.error(f"{root} has no .tellback folder. Start this in the project's own folder")
    if said.do == "open":
        return show(root, said.port, said.name, browser=not said.no_browser)
    if said.do == "health":
        return health(root, said.what)
    if said.do == "claims":
        told, wrong = shown(root) if said.run else claims(root)
        for line in told + wrong:
            say(line)
        return bool(wrong)
    if said.do == "review":
        return reviewed(ask, root, said)
    if said.do == "export" and len(said.what) != 1:
        ask.error("say where to save the page: python -m tellback export FILE.html")
    return record(root, said.name, Path(said.what[0]) if said.do == "export" else None)


def health(root: Path, wanted: list[str]) -> int:
    """Measure the parts, and fail where one is worse than the project allows."""
    live = Live(root, lambda _, news: say(news["says"]) if "station" not in news else None)
    wrong = live.measure_all()
    if wrong:
        say(wrong)
        return 1
    live.break_all(wanted or [p for p, x in live.news()["health"]["parts"].items() if x["tests"]])
    told: Data = live.news()["health"]
    bad: list[str] = []
    for part, one in sorted(told["parts"].items(), key=lambda x: (-len(x[1]["attention"]), x[0])):
        if wanted and part not in wanted:
            continue
        open_ones = [f"{told['asks'][a['id']]['name']} ({a['state']})" for a in one["asks"]
                     if a["state"] not in ("proven", "skipped")]  # fmt: skip
        proven = f"{part}: {one['proven']} of {one['of']} proven"
        say(f"{proven}. Open: {', '.join(open_ones) or 'nothing'}")
        if one["proven"] < one["least"]:
            bad.append(f"{proven}, but .tellback/questions.toml asks for {one['least']}")
    for line in bad:
        say(line)
    return bool(bad)


def record(root: Path, name: str, file: Path | None) -> int:
    """Play every scenario, and fail when something doesn't fit. Save the page if asked to."""

    def follow(kind: str, news: Data) -> None:
        if kind == "run" and "station" not in news:
            say(news["says"])

    live = Live(root, follow, name=name)
    wrong = live.play(live.known())
    about = ABOUT.format(time.strftime("%d %b %Y, %H:%M"))
    told: Data = {**overview(live), "live": False, "state": "A recording", "about": about}
    text, bad = page(root, told)
    known = live.story.parts.table(".tellback/skips.toml").get("findings", {})
    found: list[str] = []
    warnings: list[str] = list(told["warnings"])
    for one in told["findings"]:
        route = told["scenarios"][one["scenario"]]["routes"][one["route"]]
        line = f"{route['test']}: {one['says']}"
        if route["test"] in known:
            warnings.append(f"{line} A person knows: {known[route['test']]}")
        else:
            found.append(line)
    problems: list[str] = [*[wrong][: bool(wrong)], *told["problems"], *bad, *found]
    keys = leaks(body(text))
    problems += [*keys, *made_up(body(text), live.runs, live.story.types)]
    for line in problems:
        say(line)
    for line in warnings:
        say(f"warning: {line}")
    routes: list[Data] = [r for s in told["scenarios"] for r in s["routes"]]
    passed = sum(r["result"] == "passed" and not r["old"] for r in routes)
    say(f"{passed} of {len(routes)} tests passed, {len(problems)} problems")
    if file and not keys:
        file.write_text(text, encoding="utf-8")
        say(f"Saved {file}")
    return int(bool(problems))


def reviewed(ask: argparse.ArgumentParser, root: Path, said: argparse.Namespace) -> int:
    """`review [BASE [HEAD]]`: a saved page, or a live one that runs it again."""
    base, head = (*said.what, "", "")[:2]
    if said.interactive and said.save:
        ask.error("Use --save for a snapshot or --interactive for a server")
    try:
        for name in filter(None, (base or base_of(root), head)):
            known(root, name)
    except ValueError as unknown:
        ask.error(str(unknown))
    if said.interactive:
        return show(
            root,
            said.port,
            said.name,
            browser=not said.no_browser,
            comparison=Comparison(base or base_of(root), said.extra_tests, head, quick=said.quick),
        )
    whole = Review(root, base or base_of(root), head, say)
    try:
        extra = said.extra_tests.resolve() if said.extra_tests else None
        now, told = whole.tell(extra, quick=said.quick, fresh=said.fresh)
        made = saved(root, now, told)
    finally:
        whole.close()
    return kept(made, told, said.save, browser=not said.no_browser)


def saved(root: Path, now: Live, told: Data) -> str:
    """The page of one review, with its recordings in it."""
    about = ABOUT.format(time.strftime("%d %b %Y, %H:%M"))
    news = {
        **overview(now, root),
        "live": False,
        "state": "A review",
        "about": about,
        "review": told,
    }
    return page(root, news)[0]


def kept(text: str, told: Data, file: Path | None, *, browser: bool) -> int:
    """Say what the review found, and save its page unless it holds a secret."""
    if keys := leaks(body(text)):
        for line in keys:
            say(line)
        return 1
    other = sum(w["other"] for w in told["ways"])
    say(f"{other} of {len(told['ways'])} routes go another way now")
    say(f"walkthroughs: {counted(told['walks'])}")
    for one in told["attention"]:
        say(f"{one['level']}: {one['says']}")
    out = file or Path(tempfile.mkdtemp(prefix="tellback-")) / "review.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    say(f"Saved {out}")
    if browser and not file:
        webbrowser.open(out.as_uri())
    return 0


def counted(walks: list[Data]) -> str:
    """How many walkthroughs of each kind, the ones to look at first."""
    said = {"fails": "fails", "broken": "fails on both", "skipped": "skipped now",
            "differs": "differs", "inside": "same end another way",
            "new": "new", "gone": "gone",
            "runs": "runs changed code", "varies": "varies", "same": "untouched",
            "unseen": "ran none of the code", "notrun": "not run"}  # fmt: skip
    many = Counter(w["status"] for w in walks)
    return ", ".join(f"{many[k]} {v}" for k, v in said.items() if many[k]) or "none"


def show(
    root: Path,
    port: int,
    name: str,
    *,
    browser: bool,
    comparison: Comparison | None = None,
) -> int:
    """Open the live page, until Ctrl+C."""
    say(f"Reading {root.name}…")
    try:
        server = Server(root, port, name)
        if comparison:
            server.comparison = comparison
            server.refresh_review()
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        say(f"Port {port} is taken, perhaps by an earlier Tellback.")
        say(f"Stop that one with Ctrl+C, or add --port {port + 1}")
        return 1
    address = f"http://{ADDRESS}:{port}/"
    say(f"Open {address} in your browser. It only listens to this computer. Ctrl+C stops it.")
    if browser:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        say("\nStopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

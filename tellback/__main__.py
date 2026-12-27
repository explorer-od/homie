"""Tellback: shows what a codebase does, from its code, its tests and what they really do.

python -m tellback open              a live page on this computer
python -m tellback export FILE.html  one page with recordings, which opens without this program
python -m tellback check             plays every scenario, and fails if a label doesn't fit
"""

import argparse
import errno
import sys
import time
import webbrowser
from pathlib import Path

from tellback.live import Live
from tellback.page import page
from tellback.serve import ADDRESS, Server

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
    ask.add_argument("do", choices=["open", "export", "check"])
    ask.add_argument("file", nargs="?", type=Path, help="where export saves the page")
    ask.add_argument("--project", type=Path, default=Path.cwd())
    ask.add_argument("--name", default="", help="what to call the project, if not by its folder")
    ask.add_argument("--port", type=int, default=8790)
    ask.add_argument("--no-browser", action="store_true", help="only print the address")
    ask.add_argument(
        "--verify",
        action="store_true",
        help="also run the configured independent tests during check or export",
    )
    said = ask.parse_args()
    root = said.project.resolve()
    if not root.is_dir():
        ask.error(f"{root} is not a project directory")
    if said.do == "open":
        return show(root, said.port, said.name, browser=not said.no_browser)
    if said.do == "export" and not said.file:
        ask.error("say where to save the page: python -m tellback export FILE.html")
    return record(root, said.name, said.file, verify_all=said.verify)


def record(root: Path, name: str, file: Path | None, *, verify_all: bool = False) -> int:
    """Play every scenario. Save the page, or without a file fail when something doesn't fit."""

    def follow(kind: str, news: dict) -> None:
        if kind == "run" and "station" not in news:
            say(news["says"])

    live = Live(root, follow, name=name)
    wrong = live.play(live.known(), verify_all=verify_all)
    about = ABOUT.format(time.strftime("%d %b %Y, %H:%M"))
    told = {**live.news(), "live": False, "state": "A recording", "about": about}
    if "journey" in told:
        say(told["journey"]["summary"])
    text, bad = page(root, told)
    problems = [wrong] * bool(wrong) + told["problems"] + bad
    for line in problems:
        say(line)
    routes = sum(len(s["routes"]) for s in told["scenarios"])
    say(f"{len(told['scenarios'])} scenarios, {routes} routes, {len(problems)} problems")
    if file:
        file.write_text(text, encoding="utf-8")
        say(f"Saved {file}")
    return int(bool(problems))


def show(root: Path, port: int, name: str, *, browser: bool) -> int:
    """Open the live page, until Ctrl+C."""
    say(f"Reading {root.name}…")
    try:
        server = Server(root, port, name)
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

"""Builds the walkthrough and shows it on this computer. `docs/walkthrough/open` starts this with the right Python."""

import argparse
import sys

from docs.walkthrough.build import BuildError, build
from docs.walkthrough.compare import ROOT, CheckError, check, keep_expected, told
from docs.walkthrough.make.repo import Repo
from docs.walkthrough.serve import PortTakenError, serve

PORT = 8737


def main(argv: list[str] | None = None) -> int:
    """Build, and show the page unless only the build was asked for."""
    parser = argparse.ArgumentParser(
        prog="docs/walkthrough/open",
        description="serve: build the page and show it. build: only build it. check: compare what this checkout does "
        "with what is expected. record: keep what this commit does as what is expected. "
        "content: the number that names the exact state of all files.",
    )
    parser.add_argument(
        "command",
        nargs="?",
        default="serve",
        choices=["serve", "build", "check", "record", "content"],
    )
    parser.add_argument(
        "--port", type=int, default=PORT, help=f"where to show it, {PORT} if not given"
    )
    given = parser.parse_args(argv)
    try:
        if given.command == "record":
            sys.stdout.write(keep_expected() + "\n")
            return 0
        if given.command == "content":
            sys.stdout.write(Repo(ROOT).content() + "\n")
            return 0
        if given.command == "check":
            report = check()
            sys.stdout.write(told(report) + "\n")
            return int(any(report["count"][state] for state in ("changed", "failed", "fixed")))
        out = build()
        if given.command == "serve":
            serve(out, given.port)
    except PortTakenError as error:
        sys.stderr.write(f"NOT STARTED  {error}\n")
        return 1
    except CheckError as error:
        sys.stderr.write(f"NOT CHECKED  {error}\n")
        return 2
    except (BuildError, OSError) as error:
        sys.stderr.write(f"NOT BUILT  {error}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

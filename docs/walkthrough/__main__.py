"""Builds the walkthrough and shows it on this computer. `docs/walkthrough/open` starts this with the right Python."""

import argparse
import sys

from docs.walkthrough.build import BuildError, build
from docs.walkthrough.serve import PortTakenError, serve

PORT = 8737


def main(argv: list[str] | None = None) -> int:
    """Build, and show the page unless only the build was asked for."""
    parser = argparse.ArgumentParser(prog="docs/walkthrough/open")
    parser.add_argument("command", nargs="?", default="serve", choices=["serve", "build"])
    parser.add_argument(
        "--port", type=int, default=PORT, help=f"where to show it, {PORT} if not given"
    )
    given = parser.parse_args(argv)
    try:
        out = build()
        if given.command == "serve":
            serve(out, given.port)
    except PortTakenError as error:
        sys.stderr.write(f"NOT STARTED  {error}\n")
        return 1
    except (BuildError, OSError) as error:
        sys.stderr.write(f"NOT BUILT  {error}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

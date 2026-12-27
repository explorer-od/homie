"""`python -m docs.walkthrough build` makes the page, `serve` makes it if needed and shows it on this computer."""

import argparse
import functools
import http.server
import sys

from docs.walkthrough.build import OUT, BuildError, build

ADDRESS = "127.0.0.1"


class Handler(http.server.SimpleHTTPRequestHandler):
    """Hands out the finished folder, quietly, and never an old copy."""

    def end_headers(self) -> None:
        """Ask the browser to look again each time, so that a new build is seen."""
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        """Say nothing for each file."""


def main(argv: list[str] | None = None) -> int:
    """Run one of the two commands."""
    parser = argparse.ArgumentParser(prog="python -m docs.walkthrough")
    parser.add_argument("command", choices=["build", "serve"])
    parser.add_argument("--port", type=int, default=8737)
    given = parser.parse_args(argv)
    try:
        if given.command == "build" or not (OUT / "index.html").is_file():
            build()
    except (BuildError, OSError) as error:
        sys.stderr.write(f"NOT BUILT  {error}\n")
        return 1
    if given.command == "serve":
        handler = functools.partial(Handler, directory=str(OUT))
        with http.server.ThreadingHTTPServer((ADDRESS, given.port), handler) as server:
            sys.stdout.write(f"open http://{ADDRESS}:{given.port}/ and press Ctrl+C to stop\n")
            sys.stdout.flush()
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())

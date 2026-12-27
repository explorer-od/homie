"""Shows the built page to this computer, and to no other."""

import errno
import functools
import http.server
import sys
from pathlib import Path

ADDRESS = "127.0.0.1"


class PortTakenError(Exception):
    """Another program already uses the port."""


class Handler(http.server.SimpleHTTPRequestHandler):
    """Hands out the finished folder, quietly, and never an old copy."""

    def end_headers(self) -> None:
        """Ask the browser to look again each time, so that a new build is seen."""
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, format: str, *args: object) -> None:
        """Say nothing for each file."""


def allowed(host: str, origin: str, port: int) -> bool:
    """Whether a request to run something comes from the page on this computer."""
    here = {f"{name}:{port}" for name in (ADDRESS, "localhost")}
    return host in here and origin == f"http://{host}"


def serve(out: Path, port: int) -> None:
    """Hand out the page until Ctrl+C."""
    handler = functools.partial(Handler, directory=str(out))
    http.server.ThreadingHTTPServer.allow_reuse_address = True
    try:
        server = http.server.ThreadingHTTPServer((ADDRESS, port), handler)
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        raise PortTakenError(
            f"port {port} is taken, perhaps by an earlier walkthrough. Stop that one, or add --port {port + 1}"
        ) from error
    with server:
        sys.stdout.write(f"\nOpen http://{ADDRESS}:{port}/ in your browser. Ctrl+C stops it.\n")
        sys.stdout.flush()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            sys.stdout.write("\nstopped\n")

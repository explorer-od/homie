"""Shows the built page to this computer, and to no other, and runs homie's code when the page asks for it."""

import errno
import functools
import http.server
import json
import subprocess
import sys
import threading
from pathlib import Path

from docs.walkthrough.asked import read
from docs.walkthrough.compare import ROOT, CheckError, check
from docs.walkthrough.make.repo import Repo
from docs.walkthrough.make.routes import followed

ADDRESS = "127.0.0.1"
LONGEST, PATIENCE_S = 100_000, 60
ONE_AT_A_TIME = threading.Lock()


class PortTakenError(Exception):
    """Another program already uses the port."""


class Handler(http.server.SimpleHTTPRequestHandler):
    """Hands out the finished folder, quietly, and never an old copy."""

    def end_headers(self) -> None:
        """Ask the browser to look again each time, so that a new build is seen."""
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def do_GET(self) -> None:
        """Hand out a file, but only under this computer's own name."""
        if self.headers.get("Host", "") in here(self.server.server_port):
            super().do_GET()
        else:
            self.send_error(403)

    def do_POST(self) -> None:
        """Run homie's code of this checkout: one typed request, or the whole check."""
        host, origin = self.headers.get("Host", ""), self.headers.get("Origin", "")
        size = self.headers.get("Content-Length", "0")
        if not allowed(host, origin, self.server.server_port):
            self._send(403, {"error": "only the page on this computer can ask for this"})
        elif self.path not in WORK:
            self._send(404, {"error": "there is nothing to run under this name"})
        elif not size.isdecimal() or int(size) > LONGEST:
            self._send(413, {"error": "the request is too long"})
        else:
            body = self.rfile.read(int(size))
            try:
                with ONE_AT_A_TIME:
                    found = WORK[self.path](body)
                self._send(200, found)
            except (ValueError, CheckError) as error:
                self._send(400, {"error": str(error)})

    def _send(self, status: int, found: dict) -> None:
        body = json.dumps(found, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        """Say nothing for each file."""


def here(port: int) -> set[str]:
    """The names this computer has for the page."""
    return {f"{name}:{port}" for name in (ADDRESS, "localhost")}


def allowed(host: str, origin: str, port: int) -> bool:
    """Whether a request to run something comes from the page on this computer."""
    return host in here(port) and origin == f"http://{host}"


def run_typed(body: bytes) -> dict:
    """Play a typed conversation on the code as it is on disk now."""
    read(body)
    command = [sys.executable, "-m", "docs.walkthrough.record.ask"]
    try:
        done = subprocess.run(
            command, cwd=ROOT, input=body, capture_output=True, timeout=PATIENCE_S, check=False
        )
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"homie did not answer within {PATIENCE_S} seconds") from error
    if done.returncode:
        last = (done.stderr.decode("utf-8", "replace").strip().splitlines() or ["no reason"])[-1]
        raise ValueError(f"homie's code stopped with an error. {last}")
    run = json.loads(done.stdout)
    status = (run["result"].get("sent") or [{}])[-1].get("status")
    verdict = {"done": "ok", "ask": "part", "unsupported": "part"}.get(status, "bad")
    route = followed(run, f"“{run['title']}”", verdict)
    return {**run, "route": route, "code": Repo(ROOT).state()["code"]}


WORK = {"/run": run_typed, "/check": lambda _: check()}


def server(out: Path, port: int) -> http.server.ThreadingHTTPServer:
    """The page's own server, not yet started."""
    handler = functools.partial(Handler, directory=str(out))
    return http.server.ThreadingHTTPServer((ADDRESS, port), handler)


def serve(out: Path, port: int) -> None:
    """Hand out the page until Ctrl+C."""
    try:
        running = server(out, port)
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        raise PortTakenError(
            f"port {port} is taken, perhaps by an earlier walkthrough. Stop that one, or add --port {port + 1}"
        ) from error
    with running:
        sys.stdout.write(f"\nOpen http://{ADDRESS}:{port}/ in your browser. Ctrl+C stops it.\n")
        sys.stdout.flush()
        try:
            running.serve_forever()
        except KeyboardInterrupt:
            sys.stdout.write("\nstopped\n")

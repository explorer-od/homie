"""The page's own server, asked over the network as a browser would."""

import http.client
import json
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest

from docs.walkthrough import serve


@pytest.fixture
def port(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[int]:
    (tmp_path / "index.html").write_text("the page", encoding="utf-8")
    monkeypatch.setitem(serve.WORK, "/run", lambda body: {"ran": len(body)})
    server = serve.server(tmp_path, 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_port
    server.shutdown()
    server.server_close()


def ask(port: int, how: str, path: str, **names: str) -> tuple[int, bytes]:
    line = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    line.request(how, path, body=b"{}" if how == "POST" else None, headers=names)
    answer = line.getresponse()
    return answer.status, answer.read()


def test_wlk7_the_page_is_shown_and_may_run_something(port: int):
    assert ask(port, "GET", "/index.html") == (200, b"the page")
    status, body = ask(port, "POST", "/run", Origin=f"http://127.0.0.1:{port}")
    assert (status, json.loads(body)) == (200, {"ran": 2})


def test_wlk7_another_site_gets_neither_page_nor_run(port: int):
    assert ask(port, "GET", "/index.html", Host="example.com")[0] == 403
    assert ask(port, "POST", "/run", Origin="https://example.com")[0] == 403
    assert ask(port, "POST", "/run")[0] == 403


def test_wlk7_nothing_else_can_be_run(port: int):
    assert ask(port, "POST", "/index.html", Origin=f"http://127.0.0.1:{port}")[0] == 404

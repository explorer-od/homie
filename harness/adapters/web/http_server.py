"""HTTP and WebSocket server adapter using aiohttp (stub for red commit)."""

from collections.abc import Callable
from dataclasses import dataclass

from aiohttp import web

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request


@dataclass(frozen=True)
class WebCallbacks:
    """Callbacks invoked by the HTTP/WebSocket adapter."""

    pair: Callable[[Pair], tuple[str, str]]
    verify: Callable[[str, str], object]
    on_hello: Callable[[object, Hello], object]
    on_request: Callable[[object, Request], Answer]
    on_stop: Callable[[], None]


def build_web_app(callbacks: WebCallbacks) -> web.Application:
    """Build an aiohttp web application wired to callbacks (stub)."""
    raise NotImplementedError

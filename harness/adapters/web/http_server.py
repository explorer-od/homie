"""HTTP and WebSocket server adapter using aiohttp."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from aiohttp import web
from pydantic import ValidationError

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

HTTP_BAD_REQUEST = 400
HTTP_UNAUTHORIZED = 401


@dataclass(frozen=True)
class WebCallbacks:
    """Callbacks invoked by the HTTP/WebSocket adapter."""

    pair: Callable[[Pair], tuple[str, str]]
    verify: Callable[[str, str], object]
    on_hello: Callable[[object, Hello], object]
    on_request: Callable[[object, Request], Answer]
    on_stop: Callable[[], None]


def _extract_bearer(header: str) -> str:
    prefix = "Bearer "
    return header.removeprefix(prefix).strip() if header.startswith(prefix) else ""


def _dispatch_text(
    callbacks: WebCallbacks, caller: object, raw: str
) -> tuple[object, Answer | None]:
    try:
        payload: dict[str, Any] = json.loads(raw)
        if payload.get("format") == "homie.hello/1":
            hello = Hello.model_validate(payload)
            return callbacks.on_hello(caller, hello), None
        req = Request.model_validate(payload)
        return caller, callbacks.on_request(caller, req)
    except (json.JSONDecodeError, ValidationError):
        err = Answer(
            format="homie.answer/1",
            request_id="invalid",
            status="failed",
            shown="Message could not be understood.",
            signal="error",
        )
        return caller, err


async def _handle_pair(callbacks: WebCallbacks, request: web.Request) -> web.Response:
    try:
        msg = Pair.model_validate(await request.json())
    except (json.JSONDecodeError, ValidationError):
        return web.json_response({"error": "invalid_pair"}, status=HTTP_BAD_REQUEST)
    try:
        patch_id, token = callbacks.pair(msg)
    except Exception:
        return web.json_response({"error": "unauthorized"}, status=HTTP_UNAUTHORIZED)
    return web.json_response({"patch_id": patch_id, "token": token})


async def _handle_ws(callbacks: WebCallbacks, request: web.Request) -> web.StreamResponse:
    token = _extract_bearer(request.headers.get("Authorization", ""))
    source = request.remote or "unknown"
    try:
        caller = callbacks.verify(token, source)
    except Exception:
        return web.json_response({"error": "unauthorized"}, status=HTTP_UNAUTHORIZED)
    ws = web.WebSocketResponse()
    await ws.prepare(request)
    async for message in ws:
        caller, answer = _dispatch_text(callbacks, caller, str(message.data))
        if answer is not None:
            await ws.send_str(answer.model_dump_json())
    return ws


def build_web_app(callbacks: WebCallbacks) -> web.Application:
    """Build an aiohttp web application wired to callbacks."""
    app = web.Application()

    async def health(_request: web.Request) -> web.Response:
        return web.json_response({"status": "ok"})

    async def pair(request: web.Request) -> web.Response:
        return await _handle_pair(callbacks, request)

    async def ws_route(request: web.Request) -> web.StreamResponse:
        return await _handle_ws(callbacks, request)

    async def on_shutdown(_app: web.Application) -> None:
        callbacks.on_stop()

    app.router.add_get("/health", health)
    app.router.add_post("/pair", pair)
    app.router.add_get("/ws", ws_route)
    app.on_shutdown.append(on_shutdown)
    return app

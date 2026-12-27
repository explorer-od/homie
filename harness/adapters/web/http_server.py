"""HTTP and WebSocket server adapter using aiohttp."""

import asyncio
import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, cast

from aiohttp import WSCloseCode, web

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.ports.errors import PortError

HTTP_BAD_REQUEST = 400
HTTP_UNAUTHORIZED = 401
HTTP_TOO_MANY_REQUESTS = 429
HTTP_SERVICE_UNAVAILABLE = 503
MAX_PAYLOAD_BYTES = 16384


class HttpAuthError(Exception):
    """Auth/availability error carrying an HTTP status code."""

    def __init__(self, status: int, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code


def _nobody_asks(_caller: object, _its_id: str, _error: str) -> None:
    """Stands in where nobody wants to know."""


@dataclass(frozen=True)
class WebCallbacks:
    """Callbacks invoked by the HTTP/WebSocket adapter."""

    pair: Callable[[Pair, str], tuple[str, str]]
    verify: Callable[[str, str], object]
    on_hello: Callable[[object, Hello], object]
    on_request: Callable[[object, Request], Answer]
    on_stop: Callable[[], None]
    on_approval: Callable[[object, Approval], Answer]
    waiting: Callable[[object], list[Answer | Approval]]
    on_sent: Callable[[object, Answer], None] | None = None
    # Told which reply couldn't be sent, or which message couldn't be handled, and the error's name.
    on_lost: Callable[[object, str, str], None] = _nobody_asks
    on_failed: Callable[[object, str, str], None] = _nobody_asks


def _extract_bearer(header: str) -> str:
    prefix = "Bearer "
    return header.removeprefix(prefix).strip() if header.startswith(prefix) else ""


FALLBACK_REQUEST_ID = "invalid"


def _failure_answer(raw_id: object) -> Answer:
    """Build the failure answer, keeping the request ID only if the answer format accepts it."""
    fields: dict[str, object] = {
        "format": "homie.answer/1",
        "status": "failed",
        "shown": "Message could not be understood.",
        "signal": "error",
    }
    try:
        return Answer.model_validate({**fields, "request_id": raw_id})
    except ValueError:
        return Answer.model_validate({**fields, "request_id": FALLBACK_REQUEST_ID})


# A message that cannot be read: bad JSON, nesting too deep, not an object, or a wrong shape.
UNREADABLE_ERRORS: tuple[type[Exception], ...] = (ValueError, TypeError, RecursionError)


def _read_object(raw: str) -> dict[str, object]:
    """Read the text as one JSON object, or raise an error from UNREADABLE_ERRORS."""
    payload: object = json.loads(raw)
    if not isinstance(payload, dict):
        raise TypeError("payload must be a JSON object")
    return cast("dict[str, object]", payload)


def _dispatch_text(
    callbacks: WebCallbacks, caller: object, raw: str
) -> tuple[object, list[Answer | Approval]]:
    """Handle one message and return what to send back."""
    raw_id: object = FALLBACK_REQUEST_ID
    try:
        data = _read_object(raw)
        raw_id = data.get("request_id", data.get("approval_id"))
        if data.get("format") == "homie.hello/1":
            caller = callbacks.on_hello(caller, Hello.model_validate(data))
            return caller, [*callbacks.waiting(caller)]
        if data.get("format") == "homie.approval/1":
            return caller, [callbacks.on_approval(caller, Approval.model_validate(data))]
        req = Request.model_validate(data)
        return caller, [callbacks.on_request(caller, req)]
    except (*UNREADABLE_ERRORS, PortError, HttpAuthError) as exc:
        answer = _failure_answer(raw_id)
        callbacks.on_failed(caller, answer.request_id, type(exc).__name__)
        return caller, [answer]


async def _handle_pair(callbacks: WebCallbacks, request: web.Request) -> web.Response:
    try:
        body: Any = await request.json()
        msg = Pair.model_validate(body)
    except (*UNREADABLE_ERRORS, web.HTTPRequestEntityTooLarge):
        return web.json_response({"error": "invalid_pair"}, status=HTTP_BAD_REQUEST)
    source = request.remote or "unknown"
    try:
        patch_id, token = await asyncio.to_thread(callbacks.pair, msg, source)
    except HttpAuthError as exc:
        return web.json_response({"error": exc.code}, status=exc.status)
    return web.json_response({"patch_id": patch_id, "token": token})


async def _send(
    callbacks: WebCallbacks, ws: web.WebSocketResponse, caller: object, reply: Answer | Approval
) -> None:
    """Send one reply, and say whether it went out."""
    try:
        await ws.send_str(reply.model_dump_json())
    except ConnectionError as exc:
        its_id = reply.request_id if isinstance(reply, Answer) else reply.approval_id
        await asyncio.to_thread(callbacks.on_lost, caller, its_id, type(exc).__name__)
        raise
    if isinstance(reply, Answer) and callbacks.on_sent is not None:
        await asyncio.to_thread(callbacks.on_sent, caller, reply)


async def _handle_ws(callbacks: WebCallbacks, request: web.Request) -> web.StreamResponse:
    token = _extract_bearer(request.headers.get("Authorization", ""))
    source = request.remote or "unknown"
    try:
        caller = await asyncio.to_thread(callbacks.verify, token, source)
    except HttpAuthError as exc:
        return web.json_response({"error": exc.code}, status=exc.status)
    ws = web.WebSocketResponse(max_msg_size=MAX_PAYLOAD_BYTES)
    await ws.prepare(request)
    async for message in ws:
        try:
            caller = await asyncio.to_thread(callbacks.verify, token, source)
        except HttpAuthError:
            await ws.close(code=WSCloseCode.POLICY_VIOLATION, message=b"unauthorized")
            break
        caller, replies = await asyncio.to_thread(
            _dispatch_text, callbacks, caller, str(message.data)
        )
        for reply in replies:
            await _send(callbacks, ws, caller, reply)
    return ws


def build_web_app(callbacks: WebCallbacks) -> web.Application:
    """Build an aiohttp web application wired to callbacks."""
    app = web.Application(client_max_size=MAX_PAYLOAD_BYTES)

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

"""HTTP and WebSocket server adapter using aiohttp."""

import asyncio
import hashlib
import json
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, cast

from aiohttp import WSCloseCode, web

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_grant_1 import Grant
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_preferences_1 import Preferences
from contracts.generated.homie_request_1 import Request
from harness.adapters.web.lists_routes import handle_list_mutate, handle_lists_get
from harness.adapters.web.page_files import (
    extract_bearer,
    extract_ws_auth,
    origin_middleware,
    serve_page_file,
)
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


WaitingItem = Answer | Approval | Grant | Preferences


@dataclass(frozen=True)
class WebCallbacks:
    """Callbacks invoked by the HTTP/WebSocket adapter."""

    pair: Callable[[Pair, str], tuple[str, str]]
    verify: Callable[[str, str], object]
    on_hello: Callable[[object, Hello], object]
    on_request: Callable[[object, Request], Answer]
    on_stop: Callable[[], None]
    on_approval: Callable[[object, Approval], Answer]
    waiting: Callable[[object], list[WaitingItem]]
    on_grant: Callable[[object, Grant], Answer] | None = None
    on_preferences: Callable[[object, dict[str, object]], Answer] | None = None
    on_items: Callable[[object, str, dict[str, object]], tuple[int, dict[str, object]]] | None = (
        None
    )
    on_activity: Callable[[object, str], tuple[int, dict[str, object]]] | None = None
    on_limits: Callable[[object, dict[str, object]], tuple[int, dict[str, object]]] | None = None
    on_lists: Callable[[object], tuple[int, dict[str, object]]] | None = None
    on_list_mutate: (
        Callable[[object, str, dict[str, object]], tuple[int, dict[str, object]]] | None
    ) = None
    # Told of which message the answer went out, couldn't be sent, or says it couldn't be handled.
    # That is a request's own id, or a name no request can have. The last two add the error's name.
    on_sent: Callable[[object, Answer, str], None] | None = None
    on_lost: Callable[[object, str, str], None] = _nobody_asks
    on_failed: Callable[[object, str, str], None] = _nobody_asks


FALLBACK_REQUEST_ID = "invalid"


@dataclass(frozen=True)
class Reply:
    """What to send back, and the name by which its message is told of."""

    said: WaitingItem
    message: str


@dataclass
class _LivePeer:
    """One connected WebSocket peer eligible for live push of waiting approvals/grants."""

    ws: web.WebSocketResponse
    token: str
    source: str
    seen: set[str]


def name_of_approval(approval_id: str) -> str:
    """A name for an approval that no request can have: a request's id is never this long."""
    return "approval:" + hashlib.sha256(approval_id.encode()).hexdigest()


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


def _reply_of(said: WaitingItem) -> Reply:
    """Something that waited for the caller, under the name of the message it belongs to."""
    if isinstance(said, Answer):
        return Reply(said, said.request_id)
    if isinstance(said, Grant):
        return Reply(said, name_of_approval(said.grant_id))
    if isinstance(said, Preferences):
        scope = str(getattr(said, "scope", "personal"))
        return Reply(said, f"pref:{scope}:{said.revision}")
    return Reply(said, name_of_approval(said.approval_id))


def _item_key(said: WaitingItem) -> str:
    """Deduplication key for live push to an already-open WebSocket."""
    if isinstance(said, Answer):
        return f"ans:{said.request_id}:{said.status}:{said.waiting}"
    if isinstance(said, Grant):
        return f"grant:{said.grant_id}:{said.stopped}"
    if isinstance(said, Preferences):
        scope = str(getattr(said, "scope", "personal"))
        return f"pref:{scope}:{said.revision}"
    return f"ask:{said.approval_id}"


def _dispatch_text(callbacks: WebCallbacks, caller: object, raw: str) -> tuple[object, list[Reply]]:
    """Handle one message and return what to send back."""
    raw_id: object = None
    named = str
    try:
        data = _read_object(raw)
        named = str if "request_id" in data else name_of_approval
        raw_id = data.get("request_id", data.get("approval_id", data.get("grant_id")))
        if data.get("format") == "homie.hello/1":
            caller = callbacks.on_hello(caller, Hello.model_validate(data))
            return caller, [_reply_of(said) for said in callbacks.waiting(caller)]
        if data.get("format") == "homie.approval/1":
            approval = Approval.model_validate(data)
            message = name_of_approval(approval.approval_id)
            ans = callbacks.on_approval(caller, approval)
            replies = [Reply(ans, message)]
            replies.extend(
                _reply_of(item)
                for item in callbacks.waiting(caller)
                if isinstance(item, Approval) and item.job_id == approval.job_id
            )
            return caller, replies
        if data.get("format") == "homie.grant/1" and callbacks.on_grant is not None:
            grant = Grant.model_validate(data)
            message = name_of_approval(grant.grant_id)
            return caller, [Reply(callbacks.on_grant(caller, grant), message)]
        if data.get("format") == "homie.preferences/1" and callbacks.on_preferences is not None:
            ans = callbacks.on_preferences(caller, data)
            replies = [Reply(ans, ans.request_id)]
            if ans.status == "done":
                replies.extend(
                    _reply_of(item)
                    for item in callbacks.waiting(caller)
                    if isinstance(item, Preferences)
                )
            return caller, replies
        req = Request.model_validate(data)
        return caller, [Reply(callbacks.on_request(caller, req), req.request_id)]
    except (*UNREADABLE_ERRORS, PortError, HttpAuthError) as exc:
        answer = _failure_answer(raw_id)
        # A message without a usable id gets a name of its own, longer than any id.
        known = answer.request_id == raw_id
        message = named(answer.request_id) if known else f"unread:{secrets.token_hex(32)}"
        callbacks.on_failed(caller, message, type(exc).__name__)
        return caller, [Reply(answer, message)]


async def _handle_session(callbacks: WebCallbacks, request: web.Request) -> web.Response:
    """Authenticated check so a phone distinguishes revocation (401) from a network drop."""
    token = extract_bearer(request.headers.get("Authorization", ""))
    source = request.remote or "unknown"
    try:
        await asyncio.to_thread(callbacks.verify, token, source)
    except HttpAuthError as exc:
        return web.json_response({"error": exc.code}, status=exc.status)
    return web.json_response({"status": "ok"})


async def _handle_items(callbacks: WebCallbacks, request: web.Request) -> web.Response:
    if callbacks.on_items is None:
        return web.json_response({"error": "not_found"}, status=404)
    token = extract_bearer(request.headers.get("Authorization", ""))
    source = request.remote or "unknown"
    try:
        caller = await asyncio.to_thread(callbacks.verify, token, source)
    except HttpAuthError as exc:
        return web.json_response({"error": exc.code}, status=exc.status)
    try:
        body = _read_object(await request.text())
    except (*UNREADABLE_ERRORS, web.HTTPRequestEntityTooLarge):
        return web.json_response({"error": "invalid_item"}, status=HTTP_BAD_REQUEST)
    action = request.match_info["action"]
    status, payload = await asyncio.to_thread(callbacks.on_items, caller, action, body)
    return web.json_response(payload, status=status)


async def _handle_activity(callbacks: WebCallbacks, request: web.Request) -> web.Response:
    if callbacks.on_activity is None:
        return web.json_response({"error": "not_found"}, status=404)
    token = extract_bearer(request.headers.get("Authorization", ""))
    source = request.remote or "unknown"
    try:
        caller = await asyncio.to_thread(callbacks.verify, token, source)
    except HttpAuthError as exc:
        return web.json_response({"error": exc.code}, status=exc.status)
    status, payload = await asyncio.to_thread(
        callbacks.on_activity, caller, request.query.get("day", "")
    )
    return web.json_response(payload, status=status)


async def _handle_limits(callbacks: WebCallbacks, request: web.Request) -> web.Response:
    if callbacks.on_limits is None:
        return web.json_response({"error": "not_found"}, status=404)
    token = extract_bearer(request.headers.get("Authorization", ""))
    source = request.remote or "unknown"
    try:
        caller = await asyncio.to_thread(callbacks.verify, token, source)
    except HttpAuthError as exc:
        return web.json_response({"error": exc.code}, status=exc.status)
    try:
        body = _read_object(await request.text())
    except (*UNREADABLE_ERRORS, web.HTTPRequestEntityTooLarge):
        return web.json_response({"error": "invalid_limits"}, status=HTTP_BAD_REQUEST)
    status, payload = await asyncio.to_thread(callbacks.on_limits, caller, body)
    return web.json_response(payload, status=status)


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
    callbacks: WebCallbacks, ws: web.WebSocketResponse, caller: object, reply: Reply
) -> None:
    """Send one reply, and say whether it went out."""
    try:
        await ws.send_str(reply.said.model_dump_json())
    except ConnectionError as exc:
        await asyncio.to_thread(callbacks.on_lost, caller, reply.message, type(exc).__name__)
        raise
    if isinstance(reply.said, Answer) and callbacks.on_sent is not None:
        await asyncio.to_thread(callbacks.on_sent, caller, reply.said, reply.message)


async def _push_waiting(callbacks: WebCallbacks, peers: list[_LivePeer], sender: _LivePeer) -> None:
    """Push newly waiting approvals, grants, or held answers to other connected sockets."""
    for peer in list(peers):
        if peer is sender or peer.ws.closed:
            continue
        try:
            caller = await asyncio.to_thread(callbacks.verify, peer.token, peer.source)
        except HttpAuthError:
            continue
        for item in await asyncio.to_thread(callbacks.waiting, caller):
            key = _item_key(item)
            if key not in peer.seen:
                peer.seen.add(key)
                await _send(callbacks, peer.ws, caller, _reply_of(item))


async def _handle_ws(
    callbacks: WebCallbacks, request: web.Request, peers: list[_LivePeer]
) -> web.StreamResponse:
    token, protocols = extract_ws_auth(request)
    source = request.remote or "unknown"
    try:
        caller = await asyncio.to_thread(callbacks.verify, token, source)
    except HttpAuthError as exc:
        return web.json_response({"error": exc.code}, status=exc.status)
    ws = web.WebSocketResponse(max_msg_size=MAX_PAYLOAD_BYTES, protocols=protocols)
    await ws.prepare(request)
    peer = _LivePeer(ws=ws, token=token, source=source, seen=set())
    peers.append(peer)
    try:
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
                peer.seen.add(_item_key(reply.said))
                await _send(callbacks, ws, caller, reply)
            await _push_waiting(callbacks, peers, peer)
    finally:
        peers.remove(peer)
    return ws


def _register_page_routes(app: web.Application, page_dir: Path) -> None:
    async def index(_request: web.Request) -> web.StreamResponse:
        return serve_page_file(page_dir, "index.html")

    async def asset(request: web.Request) -> web.StreamResponse:
        return serve_page_file(page_dir, request.match_info["name"])

    app.router.add_get("/", index)
    app.router.add_get("/{name:.+}", asset)


def build_web_app(
    callbacks: WebCallbacks,
    *,
    page_dir: Path | None = None,
    allowed_hosts: frozenset[str] = frozenset(),
) -> web.Application:
    """Build an aiohttp web application wired to callbacks."""
    app = web.Application(
        client_max_size=MAX_PAYLOAD_BYTES,
        middlewares=[origin_middleware(allowed_hosts)],
    )
    peers: list[_LivePeer] = []

    async def health(_request: web.Request) -> web.Response:
        return web.json_response({"status": "ok"})

    async def on_shutdown(_app: web.Application) -> None:
        callbacks.on_stop()

    app.router.add_get("/health", health)
    app.router.add_get("/session", partial(_handle_session, callbacks))
    app.router.add_post("/items/{action}", partial(_handle_items, callbacks))
    app.router.add_get("/activity", partial(_handle_activity, callbacks))
    app.router.add_post("/limits", partial(_handle_limits, callbacks))
    app.router.add_get(
        "/lists", partial(handle_lists_get, callbacks.verify, callbacks.on_lists, HttpAuthError)
    )
    app.router.add_post(
        "/lists/{collection}/mutate",
        partial(handle_list_mutate, callbacks.verify, callbacks.on_list_mutate, HttpAuthError),
    )
    app.router.add_post("/pair", partial(_handle_pair, callbacks))
    app.router.add_get("/ws", partial(_handle_ws, callbacks, peers=peers))
    if page_dir is not None:
        _register_page_routes(app, page_dir)
    app.on_shutdown.append(on_shutdown)
    return app

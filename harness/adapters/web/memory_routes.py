"""HTTP route handlers for authenticated Memory endpoints (Spec 008 T05)."""

import asyncio
import json
from collections.abc import Callable
from contextlib import suppress
from functools import partial
from typing import cast

from aiohttp import web

from harness.adapters.web.page_files import extract_bearer

HTTP_BAD_REQUEST = 400
UNREADABLE_ERRORS: tuple[type[Exception], ...] = (ValueError, TypeError, RecursionError)

VerifyFn = Callable[[str, str], object]
MemoryFn = Callable[[object, str, dict[str, object]], tuple[int, dict[str, object]]]


async def _auth(
    verify: VerifyFn, auth_err: type[Exception], request: web.Request
) -> tuple[object | None, web.Response | None]:
    token = extract_bearer(request.headers.get("Authorization", ""))
    source = request.remote or "unknown"
    try:
        return await asyncio.to_thread(verify, token, source), None
    except auth_err as exc:
        code = getattr(exc, "code", "unauthorized")
        return None, web.json_response({"error": code}, status=getattr(exc, "status", 401))


async def _handle_no_body(
    verify: VerifyFn,
    on_memory: MemoryFn | None,
    auth_err: type[Exception],
    action: str,
    request: web.Request,
) -> web.Response:
    if on_memory is None:
        return web.json_response({"error": "not_found"}, status=404)
    caller, err = await _auth(verify, auth_err, request)
    if err is not None:
        return err
    body: dict[str, object] = {}
    if "fact_id" in request.match_info:
        body["fact_id"] = request.match_info["fact_id"]
    status, payload = await asyncio.to_thread(on_memory, caller, action, body)
    return web.json_response(payload, status=status)


async def _handle_post(
    verify: VerifyFn,
    on_memory: MemoryFn | None,
    auth_err: type[Exception],
    action: str,
    request: web.Request,
) -> web.Response:
    if on_memory is None:
        return web.json_response({"error": "not_found"}, status=404)
    caller, err = await _auth(verify, auth_err, request)
    if err is not None:
        return err
    try:
        parsed = json.loads(await request.text())
        if not isinstance(parsed, dict):
            raise TypeError("body must be a JSON object")
    except (*UNREADABLE_ERRORS, web.HTTPRequestEntityTooLarge):
        return web.json_response({"error": "invalid_json"}, status=HTTP_BAD_REQUEST)
    body = cast("dict[str, object]", parsed)
    if "suggestion_id" in request.match_info:
        body = {**body, "suggestion_id": request.match_info["suggestion_id"]}
    status, payload = await asyncio.to_thread(on_memory, caller, action, body)
    return web.json_response(payload, status=status)


_PURGE_INTERVAL_S = 0.05
_PURGE_TASK_KEY: web.AppKey[asyncio.Task[None]] = web.AppKey("memory_purge_task", asyncio.Task)


def register_memory_routes(
    app: web.Application,
    verify: VerifyFn,
    on_memory: MemoryFn | None,
    auth_err: type[Exception],
    *,
    on_purge: Callable[[], object] | None = None,
) -> None:
    """Register authenticated Memory routes and optional idle-expiry background task."""
    no_body = partial(_handle_no_body, verify, on_memory, auth_err)
    post = partial(_handle_post, verify, on_memory, auth_err)
    app.router.add_get("/memory", partial(no_body, "state"))
    app.router.add_get("/facts", partial(no_body, "facts_get"))
    app.router.add_delete("/facts/{fact_id}", partial(no_body, "fact_delete"))
    app.router.add_post("/memory/suggestions", partial(post, "suggest"))
    app.router.add_post("/memory/suggestions/{suggestion_id}/decide", partial(post, "decide"))
    app.router.add_post("/memory/retention", partial(post, "retention"))
    app.router.add_post("/memory/export", partial(post, "export"))
    if on_purge is None:
        return

    async def _loop() -> None:
        while True:
            await asyncio.sleep(_PURGE_INTERVAL_S)
            with suppress(Exception):
                await asyncio.to_thread(on_purge)

    async def _start(target: web.Application) -> None:
        target[_PURGE_TASK_KEY] = asyncio.create_task(_loop())

    async def _stop(target: web.Application) -> None:
        task = target.get(_PURGE_TASK_KEY)
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    app.on_startup.append(_start)
    app.on_cleanup.append(_stop)

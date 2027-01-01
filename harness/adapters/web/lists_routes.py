"""HTTP route handlers for authenticated phone /lists endpoints (018 T03)."""

import asyncio
import json
from collections.abc import Callable
from typing import cast

from aiohttp import web

from harness.adapters.web.page_files import extract_bearer

HTTP_BAD_REQUEST = 400
UNREADABLE_ERRORS: tuple[type[Exception], ...] = (ValueError, TypeError, RecursionError)

VerifyFn = Callable[[str, str], object]
ReadListsFn = Callable[[object], tuple[int, dict[str, object]]]
MutateListFn = Callable[[object, str, dict[str, object]], tuple[int, dict[str, object]]]


async def handle_lists_get(
    verify: VerifyFn, on_lists: ReadListsFn | None, auth_err: type[Exception], request: web.Request
) -> web.Response:
    """Authenticate bearer caller and return household collections."""
    if on_lists is None:
        return web.json_response({"error": "not_found"}, status=404)
    token = extract_bearer(request.headers.get("Authorization", ""))
    source = request.remote or "unknown"
    try:
        caller = await asyncio.to_thread(verify, token, source)
    except auth_err as exc:
        code = getattr(exc, "code", "unauthorized")
        return web.json_response({"error": code}, status=getattr(exc, "status", 401))
    status, payload = await asyncio.to_thread(on_lists, caller)
    return web.json_response(payload, status=status)


async def handle_list_mutate(
    verify: VerifyFn,
    on_mutate: MutateListFn | None,
    auth_err: type[Exception],
    request: web.Request,
) -> web.Response:
    """Authenticate bearer caller and apply one collection mutation."""
    if on_mutate is None:
        return web.json_response({"error": "not_found"}, status=404)
    token = extract_bearer(request.headers.get("Authorization", ""))
    source = request.remote or "unknown"
    try:
        caller = await asyncio.to_thread(verify, token, source)
    except auth_err as exc:
        code = getattr(exc, "code", "unauthorized")
        return web.json_response({"error": code}, status=getattr(exc, "status", 401))
    try:
        parsed = json.loads(await request.text())
        if not isinstance(parsed, dict):
            raise TypeError("not an object")
    except (*UNREADABLE_ERRORS, web.HTTPRequestEntityTooLarge):
        return web.json_response({"error": "invalid_list_mutation"}, status=HTTP_BAD_REQUEST)
    collection = request.match_info.get("collection", "")
    body = cast("dict[str, object]", parsed)
    status, payload = await asyncio.to_thread(on_mutate, caller, collection, body)
    return web.json_response(payload, status=status)

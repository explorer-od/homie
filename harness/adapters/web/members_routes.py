"""HTTP route handlers for admin member-code and patch-ownership management (018 R4)."""

import asyncio
import json
from collections.abc import Callable
from functools import partial
from typing import cast

from aiohttp import web

from harness.adapters.web.page_files import extract_bearer

HTTP_BAD_REQUEST = 400
UNREADABLE_ERRORS: tuple[type[Exception], ...] = (ValueError, TypeError, RecursionError)

VerifyFn = Callable[[str, str], object]
MembersFn = Callable[[object, str, dict[str, object]], tuple[int, dict[str, object]]]


async def handle_patches_get(
    verify: VerifyFn, on_members: MembersFn | None, auth_err: type[Exception], request: web.Request
) -> web.Response:
    """Serve GET /patches for authenticated admin phone callers."""
    if on_members is None:
        return web.json_response({"error": "not_found"}, status=404)
    token = extract_bearer(request.headers.get("Authorization", ""))
    source = request.remote or "unknown"
    try:
        caller = await asyncio.to_thread(verify, token, source)
    except auth_err as exc:
        code = getattr(exc, "code", "unauthorized")
        return web.json_response({"error": code}, status=getattr(exc, "status", 401))
    status, payload = await asyncio.to_thread(on_members, caller, "patches", {})
    return web.json_response(payload, status=status)


async def handle_members_post(
    verify: VerifyFn,
    on_members: MembersFn | None,
    auth_err: type[Exception],
    action: str,
    request: web.Request,
) -> web.Response:
    """Serve POST /members/code and POST /patches/ownership for authenticated admin callers."""
    if on_members is None:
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
            raise TypeError("body must be a JSON object")
    except (*UNREADABLE_ERRORS, web.HTTPRequestEntityTooLarge):
        return web.json_response({"error": "invalid_json"}, status=HTTP_BAD_REQUEST)
    status, payload = await asyncio.to_thread(
        on_members, caller, action, cast("dict[str, object]", parsed)
    )
    return web.json_response(payload, status=status)


def register_member_routes(
    app: web.Application, verify: VerifyFn, on_members: MembersFn | None, auth_err: type[Exception]
) -> None:
    """Register admin member-code and patch-ownership routes on the aiohttp app."""
    app.router.add_post(
        "/members/code",
        partial(handle_members_post, verify, on_members, auth_err, "code"),
    )
    app.router.add_get("/patches", partial(handle_patches_get, verify, on_members, auth_err))
    app.router.add_post(
        "/patches/ownership",
        partial(handle_members_post, verify, on_members, auth_err, "ownership"),
    )

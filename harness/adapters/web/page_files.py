"""Phone page static serving, origin/Host guard and WebSocket subprotocol auth (006 T06, ADP-2)."""

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import cast

from aiohttp import web
from aiohttp.typedefs import Middleware

HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404
WS_PROTOCOL = "homie.v1"
WS_AUTH_PREFIX = "homie.token."
PAGE_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
PAGE_HEADERS = {
    "Content-Security-Policy": PAGE_CSP,
    "X-Content-Type-Options": "nosniff",
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
}
MEDIA_TYPES = {
    ".html": "text/html",
    ".js": "text/javascript",
    ".css": "text/css",
}
# All that a patch needs. Everything else at its door does not exist.
PATCH_PATHS = ("/health", "/pair", "/ws")
Handler = Callable[[web.Request], Awaitable[web.StreamResponse]]


def extract_bearer(header: str) -> str:
    """Return the token after ``Bearer ``, or empty when absent."""
    prefix = "Bearer "
    return header.removeprefix(prefix).strip() if header.startswith(prefix) else ""


def extract_ws_auth(request: web.Request) -> tuple[str, tuple[str, ...]]:
    """Read a WebSocket token from Bearer or ``homie.v1`` + ``homie.token.<token>`` subprotocols."""
    bearer = extract_bearer(request.headers.get("Authorization", ""))
    if bearer:
        return bearer, ()
    raw = request.headers.get("Sec-WebSocket-Protocol", "")
    parts = [part.strip() for part in raw.split(",") if part.strip()]
    if WS_PROTOCOL not in parts:
        return "", ()
    for part in parts:
        if part.startswith(WS_AUTH_PREFIX):
            token = part.removeprefix(WS_AUTH_PREFIX)
            if token:
                return token, (WS_PROTOCOL,)
    return "", ()


def _listening_hostnames(request: web.Request) -> frozenset[str]:
    """Derive allowed hostnames from the listening socket when none were configured."""
    raw: object = (
        request.transport.get_extra_info("sockname") if request.transport is not None else None
    )
    if not isinstance(raw, tuple):
        return frozenset()
    sock = cast("tuple[object, ...]", raw)
    return frozenset({str(sock[0]), "localhost", "127.0.0.1", "::1"})


def _at_patch_door(request: web.Request) -> bool:
    """Whether the request came through the encrypted door, which only patches use."""
    return request.transport is not None and bool(request.transport.get_extra_info("ssl_object"))


def _refused_at_patch_door(request: web.Request) -> web.Response | None:
    """Only a browser names an origin. The host is whatever address the setup text gave."""
    if "Origin" in request.headers:
        return web.json_response({"error": "forbidden_origin"}, status=HTTP_FORBIDDEN)
    if request.path not in PATCH_PATHS:
        return web.json_response({"error": "not_found"}, status=HTTP_NOT_FOUND)
    return None


def origin_middleware(allowed_hosts: frozenset[str]) -> Middleware:
    """Refuse foreign Host or Origin headers while allowing devices on allowed hosts."""

    @web.middleware
    async def guard(request: web.Request, handler: Handler) -> web.StreamResponse:
        if _at_patch_door(request):
            return _refused_at_patch_door(request) or await handler(request)
        if allowed_hosts:
            allowed = request.host in allowed_hosts
        else:
            allowed = (request.url.host or "") in _listening_hostnames(request)
        if not allowed:
            return web.json_response({"error": "forbidden_host"}, status=HTTP_FORBIDDEN)
        origin = request.headers.get("Origin", "")
        if origin and origin != f"{request.scheme}://{request.host}":
            return web.json_response({"error": "forbidden_origin"}, status=HTTP_FORBIDDEN)
        return await handler(request)

    return guard


def serve_page_file(root: Path, relative: str) -> web.StreamResponse:
    """Serve one static page file strictly inside ``root`` (or sibling ``client/client.js``)."""
    base = root.resolve()
    target = (base / relative).resolve()
    if relative == "client.js" and not target.is_file():
        base = (root.resolve().parent / "client").resolve()
        target = (base / "client.js").resolve()
    media = MEDIA_TYPES.get(target.suffix)
    if media is None or not target.is_relative_to(base) or not target.is_file():
        return web.Response(status=HTTP_NOT_FOUND, text="not found")
    return web.Response(
        body=target.read_bytes(),
        content_type=media,
        charset="utf-8",
        headers=PAGE_HEADERS,
    )


def register_page_routes(app: web.Application, page_dir: Path) -> None:
    """Serve the phone page index and static assets."""

    async def page(request: web.Request) -> web.StreamResponse:
        return serve_page_file(page_dir, request.match_info.get("name", "index.html"))

    app.router.add_get("/", page)
    app.router.add_get("/{name:.+}", page)

"""Tests for 008/T05: HTTP memory_routes adapter (auth, bad JSON, missing callback)."""

import asyncio

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from harness.adapters.web.http_server import HttpAuthError
from harness.adapters.web.memory_routes import register_memory_routes

HTTP_OK = 200
HTTP_BAD_REQUEST = 400
HTTP_UNAUTHORIZED = 401
HTTP_NOT_FOUND = 404


def test_web_008_memory_routes_auth_json_and_missing_handler() -> None:
    """Memory HTTP routes enforce auth, reject bad JSON, and 404 when unconfigured."""

    def verify(bearer: str, _source: str) -> object:
        if bearer != "good":
            raise HttpAuthError(HTTP_UNAUTHORIZED, "unauthorized")
        return {"user": "ok"}

    seen: list[tuple[str, dict[str, object]]] = []

    def handler(
        _caller: object, action: str, body: dict[str, object]
    ) -> tuple[int, dict[str, object]]:
        seen.append((action, body))
        return HTTP_OK, {"action": action, "ok": True}

    async def scenario() -> None:
        app = web.Application()
        register_memory_routes(app, verify, handler, HttpAuthError)
        async with TestClient(TestServer(app)) as client:
            assert (await client.get("/memory")).status == HTTP_UNAUTHORIZED
            assert (await client.get("/facts")).status == HTTP_UNAUTHORIZED
            assert (await client.delete("/facts/f1")).status == HTTP_UNAUTHORIZED
            assert (
                await client.post("/memory/retention", data="not-json")
            ).status == HTTP_UNAUTHORIZED

            hdr = {"Authorization": "Bearer good"}
            assert (await client.get("/memory", headers=hdr)).status == HTTP_OK
            assert (await client.get("/facts", headers=hdr)).status == HTTP_OK
            assert (await client.delete("/facts/f1", headers=hdr)).status == HTTP_OK
            assert (
                await client.post("/memory/retention", headers=hdr, data="not-json")
            ).status == HTTP_BAD_REQUEST
            assert (
                await client.post("/memory/retention", headers=hdr, json=["not-a-dict"])
            ).status == HTTP_BAD_REQUEST
            assert (
                await client.post("/memory/suggestions/s1/decide", headers=hdr, json={"yes": True})
            ).status == HTTP_OK

        # Unconfigured callback returns 404 across GET, DELETE, POST.
        empty_app = web.Application()
        register_memory_routes(empty_app, verify, None, HttpAuthError)
        async with TestClient(TestServer(empty_app)) as client:
            hdr = {"Authorization": "Bearer good"}
            assert (await client.get("/memory", headers=hdr)).status == HTTP_NOT_FOUND
            assert (await client.delete("/facts/f1", headers=hdr)).status == HTTP_NOT_FOUND
            assert (
                await client.post("/memory/retention", headers=hdr, json={})
            ).status == HTTP_NOT_FOUND

    asyncio.run(scenario())
    assert [a for a, _ in seen] == ["state", "facts_get", "fact_delete", "decide"]

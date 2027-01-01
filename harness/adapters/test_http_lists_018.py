"""Unit tests for unwired /lists HTTP routes (018 T03, ADP-1)."""

import asyncio

from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_answer_1 import Answer
from harness.adapters.web.http_server import WebCallbacks, build_web_app


def _ok_answer() -> Answer:
    return Answer(format="homie.answer/1", request_id="r", status="done")


def test_adp1_lists_routes_return_404_when_callbacks_unwired() -> None:
    """When on_lists / on_list_mutate callbacks are omitted, routes cleanly return 404."""
    callbacks = WebCallbacks(
        pair=lambda _p, _s: ("p1", "t1"),
        verify=lambda _t, _s: object(),
        on_hello=lambda c, _h: c,
        on_request=lambda _c, _r: _ok_answer(),
        on_stop=lambda: None,
        on_approval=lambda _c, _a: _ok_answer(),
        waiting=lambda _c: [],
        on_lists=None,
        on_list_mutate=None,
    )

    async def run() -> tuple[int, int]:
        async with TestClient(TestServer(build_web_app(callbacks))) as client:
            r1 = await client.get("/lists")
            r2 = await client.post("/lists/shopping/mutate", json={"action": "add", "value": "x"})
            return r1.status, r2.status

    assert asyncio.run(run()) == (404, 404)

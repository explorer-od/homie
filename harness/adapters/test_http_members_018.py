"""HTTP adapter tests for unwired member/patch routes (018 R4)."""

import asyncio

from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_answer_1 import Answer
from harness.adapters.web.http_server import WebCallbacks, build_web_app

_NOT_FOUND = 404


def test_web_018_members_routes_return_404_when_unwired() -> None:
    """018 R4: Unwired on_members callback returns 404 on /patches and /members/code."""

    def _ans(*_a: object) -> Answer:
        return Answer(format="homie.answer/1", request_id="r", status="done", shown="ok")

    cb = WebCallbacks(
        pair=lambda _p, _s: ("p", "t"),
        verify=lambda _t, _s: object(),
        on_hello=lambda c, _h: c,
        on_request=_ans,
        on_stop=lambda: None,
        on_approval=_ans,
        waiting=lambda _c: [],
        on_members=None,
    )

    async def _run() -> None:
        async with TestClient(TestServer(build_web_app(cb))) as client:
            assert (await client.get("/patches")).status == _NOT_FOUND
            assert (
                await client.post("/members/code", json={"member": "asha"})
            ).status == _NOT_FOUND
            own: dict[str, object] = {"patch_id": "p", "personal": False, "people": []}
            assert (await client.post("/patches/ownership", json=own)).status == _NOT_FOUND

    asyncio.run(_run())

"""What was held for a patch is not lost by the patch either (PAT-2, TST-1)."""

import asyncio
import io
import json
from typing import Any

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer

from tests.standins.patch import StandInPatch, run_standin_cli_async


def _answer(request_id: str, shown: str, **more: object) -> dict[str, Any]:
    base = {"format": "homie.answer/1", "request_id": request_id, "status": "done", "shown": shown}
    return base | more


class Later:
    """The first request waits; its answer is held until the next hello."""

    def __init__(self) -> None:
        self.asked = ""
        self.sent_held = False

    async def pair(self, _request: web.Request) -> web.Response:
        """Give any code a token."""
        return web.json_response({"patch_id": "p", "token": "t"})

    async def socket(self, request: web.Request) -> web.WebSocketResponse:
        """Answer the way Homie does around a held answer."""
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for message in ws:
            data: dict[str, Any] = json.loads(str(message.data))
            kind = data.get("format")
            if kind == "homie.hello/1" and self.asked and not self.sent_held:
                self.sent_held = True
                await ws.send_json(_answer(self.asked, "Rs 120"))
            elif kind == "homie.hello/1":
                continue
            elif kind != "homie.request/1":
                await ws.send_json(_answer("invalid", "", status="failed"))
            elif not self.asked:
                self.asked = data["request_id"]
                await ws.send_json(_answer(self.asked, "wait", status="ask", waiting=True))
            else:
                await ws.send_json(_answer(data["request_id"], "second"))
        return ws


def _app(server: Later) -> web.Application:
    app = web.Application()
    app.router.add_post("/pair", server.pair)
    app.router.add_get("/ws", server.socket)
    return app


def test_pat2_a_patch_that_just_started_collects_what_was_held() -> None:
    async def run() -> list[str]:
        server = Later()
        server.asked = "before-the-restart"
        async with TestServer(_app(server)) as running, aiohttp.ClientSession() as session:
            url = str(running.make_url("/"))
            held = await StandInPatch("kitchen").collect(url, session=session)
        return [a.shown for a in held]

    assert asyncio.run(run()) == ["Rs 120"]


def test_pat2_the_typed_patch_shows_what_was_held() -> None:
    out = io.StringIO()

    async def run() -> None:
        async with TestServer(_app(Later())) as running:
            args = ["kitchen", "--url", str(running.make_url("/")), "--code", "PAIR-1"]
            await run_standin_cli_async(args, lines=["price", "list"], out=out)

    asyncio.run(run())
    assert "Rs 120" in out.getvalue()
    assert "second" in out.getvalue()


class Old:
    """Hands over an answer from before the restart ahead of the reply."""

    async def socket(self, request: web.Request) -> web.WebSocketResponse:
        """Send the held answer at the hello, and each reply under its own number."""
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for message in ws:
            data: dict[str, Any] = json.loads(str(message.data))
            if data.get("format") == "homie.hello/1":
                await ws.send_json(_answer("before-the-restart", "old"))
            else:
                await ws.send_json(_answer(data["request_id"], "new"))
        return ws


def test_pat2_an_answer_from_before_a_restart_is_not_taken_for_the_reply() -> None:
    async def run() -> tuple[str, list[str]]:
        app = web.Application()
        app.router.add_get("/ws", Old().socket)
        async with TestServer(app) as running, aiohttp.ClientSession() as session:
            patch = StandInPatch("kitchen")
            patch.hold_talk()
            url = str(running.make_url("/"))
            reply = await patch.send_over_ws(url, "now", "list", session=session)
        return reply.shown, [a.shown for a in patch.later]

    assert asyncio.run(run()) == ("new", ["old"])

"""The patch and the trial window show an answer that arrives after the yes (PAT-2, TST-1)."""

import asyncio
import io
import json
from typing import Any

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer

from tests.standins import trial
from tests.standins.patch import StandInPatch
from tests.standins.test_patch_later import Holding


def _answer(request_id: str, status: str, shown: str = "") -> dict[str, Any]:
    return {"format": "homie.answer/1", "request_id": request_id, "status": status, "shown": shown}


def _waiting(request_id: str) -> dict[str, Any]:
    return _answer(request_id, "ask", "wait") | {"waiting": True}


def _failed() -> dict[str, Any]:
    return _answer("invalid", "failed")


class Answered(Holding):
    """Its held answer is ready as soon as the request has been told to wait."""

    async def pair(self, _request: web.Request) -> web.Response:
        """Give any code a token."""
        return web.json_response({"patch_id": "p", "token": "t"})

    async def socket(self, request: web.Request) -> web.WebSocketResponse:
        """As Homie does, hand held answers only to the patch, never to the phone."""
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for message in ws:
            data: dict[str, Any] = json.loads(str(message.data))
            if data.get("format") == "homie.hello/1":
                while self.held and "speaker" in data["working_parts"]:
                    await ws.send_json(self.held.pop(0))
            elif data.get("format") == "homie.request/1":
                self.first = data["request_id"]
                await ws.send_json(_waiting(self.first))
            else:
                await ws.send_json(_failed())
        return ws

    def ready(self) -> None:
        """Hold the answer of the first request."""
        self.held.append(_answer(self.first, "done", "Rs 120"))


def _app(server: Answered) -> web.Application:
    app = web.Application()
    app.router.add_post("/pair", server.pair)
    app.router.add_get("/ws", server.socket)
    return app


async def _collect() -> list[str]:
    server = Answered()
    patch = StandInPatch("kitchen")
    patch.hold_talk()
    async with TestServer(_app(server)) as running, aiohttp.ClientSession() as session:
        url = str(running.make_url("/"))
        await patch.send_over_ws(url, "one", "price", session=session)
        server.ready()
        return [a.shown for a in await patch.collect(url, session=session)]


def test_pat2_a_patch_collects_what_was_held_for_it() -> None:
    assert asyncio.run(_collect()) == ["Rs 120"]


async def _window() -> str:
    server = Answered()
    out = io.StringIO()
    typed = iter(["price of shampoo\n", "waiting\n"])

    def read() -> str:
        line = next(typed, "")
        if line == "waiting\n":
            server.ready()
        return line

    async with TestServer(_app(server)) as running:
        url = str(running.make_url("/"))
        args = ["--url", url, "--code", "PAIR-1", "--approver-code", "PAIR-2"]
        await trial.run_trial_async(args, read=read, out=out)
    return out.getvalue()


def test_tst1_the_window_shows_the_patch_its_later_answer() -> None:
    assert "kitchen: [done] Rs 120" in asyncio.run(_window())

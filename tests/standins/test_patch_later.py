"""A stand-in patch takes an answer that arrives after a yes (PAT-2, TST-1)."""

import asyncio
import json
from typing import Any

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer

from tests.standins.patch import StandInPatch


def _answer(request_id: str, shown: str, **more: object) -> dict[str, Any]:
    base = {"format": "homie.answer/1", "request_id": request_id, "status": "done", "shown": shown}
    return base | more


class Holding:
    """A server that holds one answer and sends it after the next hello."""

    def __init__(self) -> None:
        self.held: list[dict[str, Any]] = []
        self.first = ""

    async def socket(self, request: web.Request) -> web.WebSocketResponse:
        """Answer the way Homie does around a held answer."""
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for message in ws:
            data: dict[str, Any] = json.loads(str(message.data))
            if data.get("format") == "homie.hello/1":
                while self.held:
                    await ws.send_json(self.held.pop(0))
            elif data.get("format") != "homie.request/1":
                await ws.send_json(_answer("invalid", "", status="failed"))
            elif not self.first:
                self.first = data["request_id"]
                await ws.send_json(_answer(self.first, "wait", status="ask", waiting=True))
            else:
                await ws.send_json(_answer(data["request_id"], "second"))
        return ws


async def _walk() -> list[str]:
    server = Holding()
    app = web.Application()
    app.router.add_get("/ws", server.socket)
    patch = StandInPatch("kitchen")
    patch.hold_talk()
    said: list[str] = []
    async with TestServer(app) as running, aiohttp.ClientSession() as session:
        url = str(running.make_url("/"))
        said += [a.shown for a in await patch.collect(url, session=session)]
        said.append((await patch.send_over_ws(url, "one", "price", session=session)).shown)
        server.held.append(_answer("one", "Rs 120"))
        said.append((await patch.send_over_ws(url, "two", "list", session=session)).shown)
        said += [a.shown for a in await patch.collect(url, session=session)]
        server.held.append(_answer("one", "Rs 120"))
        said += [a.shown for a in await patch.collect(url, session=session)]
    return said


def test_pat2_a_later_answer_is_taken_and_never_mistaken_for_a_new_one() -> None:
    assert asyncio.run(_walk()) == ["wait", "second", "Rs 120"]

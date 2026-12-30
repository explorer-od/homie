"""The trial window pairs, says, shows what waits and sends the yes or no (TST-1, TST-3)."""

import asyncio
import io
import json
import runpy
from typing import Any

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from tests.standins import trial

ASKED = {
    "format": "homie.approval/1",
    "approval_id": "ask-1",
    "job_id": "job-1",
    "title": "Pretend shop: price",
    "receiver": "Pretend shop",
    "details": "shampoo",
    "undoable": False,
    "expires_at": 100,
}


class PretendServer:
    """Answers like Homie, and remembers what it was sent."""

    def __init__(self) -> None:
        self.got: list[dict[str, Any]] = []
        self.pending = True

    async def pair(self, _request: web.Request) -> web.Response:
        """Give any code a token."""
        return web.json_response({"patch_id": "p", "token": "t"})

    async def socket(self, request: web.Request) -> web.WebSocketResponse:
        """Record each message and reply to it."""
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for message in ws:
            data: dict[str, Any] = json.loads(str(message.data))
            self.got.append(data)
            for reply in self._replies(data):
                await ws.send_json(reply)
        return ws

    def _replies(self, data: dict[str, Any]) -> list[dict[str, Any]]:
        asked = data.get("request_id", "r")
        answer = {"format": "homie.answer/1", "request_id": asked, "status": "done", "shown": "ok"}
        kind = data.get("format")
        if kind == "homie.request/1":
            if data["text"] == "break":
                return [{"format": "nonsense"}]
            waits = data["text"].startswith("price")
            return [answer | ({"status": "ask", "waiting": True} if waits else {})]
        if kind == "homie.approval/1":
            return [answer | {"shown": f"said {data['decision']}"}]
        if kind == "homie.hello/1":
            return [ASKED] if self.pending and self.phone_hello(data) else []
        return [answer | {"status": "failed"}]

    def phone_hello(self, data: dict[str, Any]) -> bool:
        """Only the phone's hello is shown what waits."""
        return "button" in data["working_parts"] and "speaker" not in data["working_parts"]


async def _run(server: PretendServer, lines: list[str]) -> str:
    app = web.Application()
    app.router.add_post("/pair", server.pair)
    app.router.add_get("/ws", server.socket)
    typed = iter(f"{line}\n" for line in lines)
    out = io.StringIO()
    async with TestServer(app) as running:
        url = str(running.make_url("/"))
        args = ["--url", url, "--code", "PAIR-1", "--approver-code", "PAIR-2"]
        await trial.run_trial_async(args, read=lambda: next(typed, ""), out=out)
    return out.getvalue()


def test_tst1_the_trial_shows_what_is_sent_and_takes_a_yes() -> None:
    server = PretendServer()
    said = asyncio.run(_run(server, ["", "price of shampoo", "yes", "stop", "never sent"]))
    assert "Everything you type here goes to Google." in said
    assert "sends exactly: shampoo" in said
    assert "to: Pretend shop; cannot be undone" in said
    assert "phone: [done] said yes" in said
    assert "never sent" not in json.dumps(server.got)


def test_tst1_languages_leaving_it_waiting_and_a_broken_reply() -> None:
    server = PretendServer()
    said = asyncio.run(_run(server, ["mr साबण संपला", "waiting", "later", "break"]))
    assert [d["language"] for d in server.got if d.get("format") == "homie.request/1"] == [
        "mr",
        "en",
    ]
    assert "phone: [done] said" not in said
    assert "No answer. Is the server running?" in said
    server.pending = False
    assert "nothing is waiting" in asyncio.run(_run(server, ["waiting"]))


def test_tst1_the_trial_runs_as_a_program(monkeypatch: pytest.MonkeyPatch) -> None:
    ran: list[bool] = []

    def run(work: Any) -> None:
        work.close()
        ran.append(True)

    monkeypatch.setattr(asyncio, "run", run)
    monkeypatch.setattr("sys.argv", ["trial"])
    runpy.run_path(trial.__file__, run_name="__main__")
    assert ran == [True]


def test_tst1_a_no_at_the_phone_is_sent_as_a_no() -> None:
    server = PretendServer()
    said = asyncio.run(_run(server, ["price of shampoo", "no"]))
    assert "phone: [done] said no" in said
    assert [d["decision"] for d in server.got if d.get("format") == "homie.approval/1"] == ["no"]


def test_tst1_trial_ignores_non_approval_frames_on_phone_hello() -> None:
    """Phone Hello may push grants or preferences; trial.py must filter for approvals only."""

    class WithGrantsAndPrefs(PretendServer):
        def _replies(self, data: dict[str, Any]) -> list[dict[str, Any]]:
            if data.get("format") == "homie.hello/1" and self.pending and self.phone_hello(data):
                return [
                    {"format": "homie.preferences/1", "revision": 1, "bindings": []},
                    {"format": "homie.grant/1", "grant_id": "g-1"},
                    ASKED,
                ]
            return super()._replies(data)

    said = asyncio.run(_run(WithGrantsAndPrefs(), ["price of shampoo", "yes", "stop"]))
    assert "sends exactly: shampoo" in said
    assert "phone: [done] said yes" in said
    assert "No answer. Is the server running?" not in said

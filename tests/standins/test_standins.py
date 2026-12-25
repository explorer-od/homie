"""Tests for the four stand-in patches (PAT-2, TST-1, TST-2, TST-3)."""

import asyncio
import io
import json
import runpy
from typing import Any

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from contracts.generated.homie_answer_1 import Answer
from tests.standins import patch as patch_mod
from tests.standins.patch import (
    PRESETS,
    DisconnectedError,
    PartFailedError,
    StandInError,
    StandInPatch,
    TalkNotHeldError,
)


def test_pat2_nothing_is_sent_unless_held() -> None:
    for preset in PRESETS:
        patch = StandInPatch(preset, language="mr")
        patch.patch_id = f"p-{preset}"
        with pytest.raises(TalkNotHeldError):
            patch.build_request("r1", "words")

        patch.hold_talk()
        req = patch.build_request("r1", "words")
        assert req.held is True
        assert req.language == "mr"
        patch.release_talk()
        with pytest.raises(TalkNotHeldError):
            patch.build_request("r2", "words")


def test_tst1_standins_cover_all_four_presets_part_failures_and_disconnect() -> None:
    with pytest.raises(ValueError, match="unknown preset"):
        StandInPatch("garage")

    patch = StandInPatch("kitchen")
    patch.patch_id = "p-kit"
    pair = patch.build_pair("PAIR-1234")
    assert pair.format == "homie.pair/1"
    hello = patch.build_hello()
    assert hello.working_parts == list(PRESETS["kitchen"])

    patch.fail_part("mic")
    patch.hold_talk()
    with pytest.raises(PartFailedError):
        patch.build_request("r1", "hello")
    patch.restore_part("mic")
    patch.restore_part("mic")

    patch.disconnect()
    assert not patch.talk_held
    with pytest.raises(DisconnectedError):
        patch.build_request("r2", "hello")
    patch.reconnect()
    patch.hold_talk()
    assert patch.build_request("r3", "hello").request_id == "r3"

    ans = Answer(format="homie.answer/1", request_id="r3", status="done", signal="ok")
    patch.receive_answer(ans)
    assert patch.last_answer == ans


def test_tst2_standin_behaviour_is_deterministic() -> None:
    patch = StandInPatch("fridge")
    patch.hold_talk()
    first = patch.build_request("r1", "check")
    second = patch.build_request("r1", "check")
    assert first == second


def test_tst3_standin_uses_only_synthetic_data() -> None:
    patch = StandInPatch("bathroom", label="Synthetic Bath")
    pair = patch.build_pair("PAIR-0001")
    assert pair.label == "Synthetic Bath"


def _make_stub_app(received: list[dict[str, Any]]) -> web.Application:
    app = web.Application()

    async def handle_pair(request: web.Request) -> web.Response:
        body = await request.json()
        if body.get("code") != "PAIR-GOOD":
            return web.json_response({"error": "unauthorized"}, status=401)
        return web.json_response({"patch_id": "p-live", "token": "tok-live"})

    async def handle_ws(request: web.Request) -> web.WebSocketResponse:
        assert request.headers.get("Authorization") == "Bearer tok-live"
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        async for msg in ws:
            data = json.loads(str(msg.data))
            received.append(data)
            if data.get("format") == "homie.request/1":
                ans = Answer(
                    format="homie.answer/1",
                    request_id=str(data["request_id"]),
                    status="done",
                    shown=f"echo:{data['text']}",
                    signal="ok",
                )
                await ws.send_str(ans.model_dump_json())
        return ws

    app.router.add_post("/pair", handle_pair)
    app.router.add_get("/ws", handle_ws)
    return app


def test_pat2_exact_presets_hello_failures_and_live_ws() -> None:
    assert PRESETS == {
        "bathroom": ("mic", "speaker", "light"),
        "kitchen": ("mic", "speaker", "screen", "light", "button"),
        "fridge": ("mic", "screen", "light", "button"),
        "nightstand": ("mic", "speaker", "screen", "light", "buzzer"),
    }
    bath = StandInPatch("bathroom", language="en")
    assert bath.build_pair("PAIR-7777").code == "PAIR-7777"
    bath.fail_part("speaker")
    assert bath.build_hello().working_parts == ["mic", "light"]
    bath.restore_part("speaker")
    bath.hold_talk()
    assert bath.build_request("r-exact", "shampoo is over").text == "shampoo is over"
    bath.disconnect()
    bath.reconnect()
    with pytest.raises(TalkNotHeldError):
        bath.build_request("r-after", "must fail")

    received: list[dict[str, Any]] = []

    async def _run_live() -> None:
        server = TestServer(_make_stub_app(received))
        await server.start_server()
        try:
            base = str(server.make_url("")).rstrip("/")
            async with aiohttp.ClientSession() as session:
                with pytest.raises(StandInError):
                    await bath.pair_http(base, "PAIR-BAD", session=session)
                pid, tok = await bath.pair_http(base, "PAIR-GOOD", session=session)
                assert pid == "p-live"
                assert tok == "tok-live"
                bath.hold_talk()
                ans = await bath.send_over_ws(base, "req-1", "shampoo is over", session=session)
                assert ans.shown == "echo:shampoo is over"
                assert bath.last_answer == ans
        finally:
            await server.close()

    asyncio.run(_run_live())
    assert [m["format"] for m in received] == ["homie.hello/1", "homie.request/1"]


def test_pat2_standin_cli_pairs_and_sends_lines(monkeypatch: pytest.MonkeyPatch) -> None:
    received: list[dict[str, Any]] = []

    async def _run_cli_live() -> None:
        server = TestServer(_make_stub_app(received))
        await server.start_server()
        try:
            base = str(server.make_url("")).rstrip("/")
            out = io.StringIO()
            await patch_mod.run_standin_cli_async(
                ["bathroom", "--url", base, "--code", "PAIR-GOOD"],
                lines=["shampoo is over", ""],
                out=out,
            )
            assert "echo:shampoo is over" in out.getvalue()
        finally:
            await server.close()

    asyncio.run(_run_cli_live())
    called: list[list[str]] = []

    async def _fake_cli_async(argv: list[str], *, lines: object, out: object) -> None:
        assert lines is not None
        assert out is not None
        called.append(list(argv))

    monkeypatch.setattr(patch_mod, "run_standin_cli_async", _fake_cli_async)
    monkeypatch.setattr("sys.argv", ["standins", "bathroom", "--url", "http://x", "--code", "C"])
    runpy.run_module("tests.standins", run_name="__main__")
    assert called == [["bathroom", "--url", "http://x", "--code", "C"]]

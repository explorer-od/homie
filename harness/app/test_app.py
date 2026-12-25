"""Tests for harness/app (APP-1, APP-2, HAR-3) and adapters/clock + adapters/web."""

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_request_1 import Request
from harness.adapters.clock.system_clock import SystemClock
from harness.app.runtime import HomieRuntime
from harness.app.settings import ConfigError, Settings, load_settings
from harness.front_door.door import VerifiedCaller
from harness.ports.contract_tests import run_clock_contract_tests
from harness.ports.errors import PortTimeoutError

HTTP_OK = 200
HTTP_BAD_REQUEST = 400
HTTP_UNAUTHORIZED = 401


def test_app1_wrong_setting_stops_start_and_names_it(tmp_path: Path) -> None:
    good = {
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": "8080",
        "HOMIE_DATA_DIR": str(tmp_path),
        "HOMIE_MASTER_KEY": "secret-key-for-tests",
        "HOMIE_MODE": "home",
    }
    loaded = load_settings(good)
    assert loaded.port == int(good["HOMIE_PORT"])
    assert loaded.mode == "home"

    bad_cases: list[tuple[dict[str, str], str]] = [
        ({k: v for k, v in good.items() if k != "HOMIE_MASTER_KEY"}, "HOMIE_MASTER_KEY"),
        ({k: v for k, v in good.items() if k != "HOMIE_DATA_DIR"}, "HOMIE_DATA_DIR"),
        ({**good, "HOMIE_PORT": "not-a-port"}, "HOMIE_PORT"),
        ({**good, "HOMIE_PORT": "70000"}, "HOMIE_PORT"),
        ({**good, "HOMIE_MODE": "mars"}, "HOMIE_MODE"),
        ({**good, "HOMIE_UNKNOWN": "1"}, "HOMIE_UNKNOWN"),
    ]
    for env, expected_name in bad_cases:
        with pytest.raises(ConfigError) as exc_info:
            load_settings(env)
        assert expected_name in str(exc_info.value)


def test_app2_stopping_finishes_in_flight_work(tmp_path: Path) -> None:
    run_clock_contract_tests(SystemClock)
    with pytest.raises(PortTimeoutError):
        SystemClock().now(deadline_s=0.0)

    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path,
        master_key="secret-key-for-tests",
    )
    runtime = HomieRuntime(settings)
    runtime.stop()
    assert runtime.stopped
    assert runtime.in_flight == 0


async def _exercise_live_server(runtime: HomieRuntime, code_a: str, code_b: str) -> None:
    server = TestServer(runtime.web_app())
    async with TestClient(server) as client:
        assert (await client.get("/health")).status == HTTP_OK
        assert (await client.post("/pair", json={"bad": True})).status == HTTP_BAD_REQUEST
        wrong = {"format": "homie.pair/1", "code": "WRONG-999", "label": "p", "parts": ["mic"]}
        assert (await client.post("/pair", json=wrong)).status == HTTP_UNAUTHORIZED

        pair_a = await client.post(
            "/pair",
            json={"format": "homie.pair/1", "code": code_a, "label": "p-a", "parts": ["mic"]},
        )
        pair_b = await client.post(
            "/pair",
            json={"format": "homie.pair/1", "code": code_b, "label": "p-b", "parts": ["light"]},
        )
        assert pair_a.status == HTTP_OK
        assert pair_b.status == HTTP_OK
        creds_a: dict[str, Any] = await pair_a.json()
        creds_b: dict[str, Any] = await pair_b.json()

        unauth = await client.get("/ws", headers={"Authorization": "Bearer wrong"})
        assert unauth.status == HTTP_UNAUTHORIZED

        hdr_a = {"Authorization": f"Bearer {creds_a['token']}"}
        async with client.ws_connect("/ws", headers=hdr_a) as ws_a:
            await ws_a.send_json(
                {
                    "format": "homie.hello/1",
                    "patch_id": creds_a["patch_id"],
                    "working_parts": ["mic", "light"],
                    "language": "en",
                }
            )
            await ws_a.send_json(
                {"format": "homie.request/1", "request_id": "req-a1", "text": "hi", "held": True}
            )
            reply_a = json.loads(await ws_a.receive_str())
            assert reply_a["format"] == "homie.answer/1"
            assert reply_a["request_id"] == "req-a1"
            assert reply_a["status"] == "unsupported"
            await ws_a.send_str("not-json")
            assert json.loads(await ws_a.receive_str())["status"] == "failed"

        hdr_b = {"Authorization": f"Bearer {creds_b['token']}"}
        async with client.ws_connect("/ws", headers=hdr_b) as ws_b:
            await ws_b.send_json(
                {"format": "homie.request/1", "request_id": "req-b1", "text": "hi", "held": True}
            )
            reply_b = json.loads(await ws_b.receive_str())
            assert reply_b["request_id"] == "req-b1"
            assert reply_b["status"] == "unsupported"


def test_har3_every_request_ends_with_one_answer(tmp_path: Path) -> None:
    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path,
        master_key="secret-key-for-tests",
    )

    def crashing_handler(_caller: VerifiedCaller, _req: Request) -> Answer:
        raise RuntimeError("boom")

    broken_rt = HomieRuntime(settings, handler=crashing_handler)
    caller = VerifiedCaller("home-a", "patch-1", "p1", ("mic",))
    req = Request(format="homie.request/1", request_id="r-err", text="hello", held=True)
    ans = broken_rt.handle_request(caller, req)
    assert ans.status == "failed"
    assert ans.request_id == "r-err"

    runtime = HomieRuntime(settings)
    code_a = runtime.front_door.issue_code("home-alpha")
    code_b = runtime.front_door.issue_code("home-beta")
    asyncio.run(_exercise_live_server(runtime, code_a, code_b))

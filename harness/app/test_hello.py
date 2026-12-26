"""HAR-3: a hello the front door refuses still gets one failure answer on a live link."""

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_answer_1 import Answer
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.front_door.door import UnauthorizedError, VerifiedCaller


def _refuse_parts(caller: VerifiedCaller, parts: list[str]) -> VerifiedCaller:
    """Act out the patch record going missing between the key check and the hello."""
    raise UnauthorizedError(f"no record for {caller.patch_id} with {len(parts)} parts")


async def _hello_refused(
    runtime: HomieRuntime, monkeypatch: pytest.MonkeyPatch
) -> list[dict[str, Any]]:
    code = runtime.front_door.issue_code("home-delta")
    async with TestClient(TestServer(runtime.web_app())) as client:
        creds: dict[str, Any] = await (
            await client.post(
                "/pair",
                json={"format": "homie.pair/1", "code": code, "label": "d", "parts": ["mic"]},
            )
        ).json()
        hdr = {"Authorization": f"Bearer {creds['token']}"}
        async with client.ws_connect("/ws", headers=hdr) as ws:
            monkeypatch.setattr(runtime.front_door, "update_parts", _refuse_parts)
            hello = {"format": "homie.hello/1", "working_parts": ["mic"], "language": "en"}
            await ws.send_str(json.dumps(hello))
            message = await ws.receive()
            assert message.type.name == "TEXT", f"connection broke: {message.type.name}"
            return [json.loads(str(message.data))]


def test_har3_a_hello_the_front_door_refuses_gets_one_failure_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = Settings("127.0.0.1", 8080, tmp_path, "secret-key-for-tests-9012")
    [received] = asyncio.run(_hello_refused(HomieRuntime(settings), monkeypatch))
    answer = Answer.model_validate(received)
    assert answer.status == "failed"
    assert answer.signal == "error"

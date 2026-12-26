"""Live-server scenarios shared by the harness/app tests (HAR-3, DOR-5)."""

import json
from typing import Any

from aiohttp.test_utils import TestClient, TestServer

from harness.app.runtime import HomieRuntime

HTTP_BAD_REQUEST = 400
HTTP_UNAUTHORIZED = 401
HTTP_TOO_MANY = 429
HTTP_UNAVAILABLE = 503


async def run_interleaved_and_revocation(runtime: HomieRuntime, seen: list[str]) -> None:
    code_a = runtime.front_door.issue_code("home-alpha")
    code_b = runtime.front_door.issue_code("home-beta")
    server = TestServer(runtime.web_app())
    async with TestClient(server) as client:
        assert (await client.post("/pair", data="not-json")).status == HTTP_BAD_REQUEST
        creds_a: dict[str, Any] = await (
            await client.post(
                "/pair",
                json={"format": "homie.pair/1", "code": code_a, "label": "a", "parts": ["mic"]},
            )
        ).json()
        creds_b: dict[str, Any] = await (
            await client.post(
                "/pair",
                json={"format": "homie.pair/1", "code": code_b, "label": "b", "parts": ["mic"]},
            )
        ).json()
        for _ in range(3):
            bad = {"format": "homie.pair/1", "code": "BAD-0000", "label": "x", "parts": ["mic"]}
            assert (await client.post("/pair", json=bad)).status == HTTP_UNAUTHORIZED
        bad = {"format": "homie.pair/1", "code": "BAD-0001", "label": "x", "parts": ["mic"]}
        assert (await client.post("/pair", json=bad)).status == HTTP_TOO_MANY
        # A slowed source is refused even with the right code (DOR-5), and the code stays usable.
        code_c = runtime.front_door.issue_code("home-alpha")
        good_c = {"format": "homie.pair/1", "code": code_c, "label": "c", "parts": ["mic"]}
        assert (await client.post("/pair", json=good_c)).status == HTTP_TOO_MANY

        hdr_a = {"Authorization": f"Bearer {creds_a['token']}"}
        hdr_b = {"Authorization": f"Bearer {creds_b['token']}"}
        async with (
            client.ws_connect("/ws", headers=hdr_a) as ws_a,
            client.ws_connect("/ws", headers=hdr_b) as ws_b,
        ):
            # Interleave two homes and verify non-dict JSON payloads never drop the socket.
            await ws_a.send_str("[]")
            assert json.loads(await ws_a.receive_str())["status"] == "failed"
            await ws_a.send_json(
                {"format": "homie.request/1", "request_id": "r-a1", "text": "a", "held": True}
            )
            assert json.loads(await ws_a.receive_str())["shown"] == "home-alpha"
            await ws_b.send_json(
                {"format": "homie.request/1", "request_id": "r-b1", "text": "b", "held": True}
            )
            assert json.loads(await ws_b.receive_str())["shown"] == "home-beta"
            # Revoking home-alpha while connected must close its socket on the next message (DOR-3).
            assert runtime.front_door.remove("home-alpha", creds_a["patch_id"])
            await ws_a.send_json(
                {"format": "homie.request/1", "request_id": "r-a2", "text": "a", "held": True}
            )
            closed_msg = await ws_a.receive()
            assert closed_msg.type.name in {"CLOSE", "CLOSED", "CLOSING"}
            # Home-beta continues working unaffected.
            await ws_b.send_json(
                {"format": "homie.request/1", "request_id": "r-b2", "text": "b", "held": True}
            )
            assert json.loads(await ws_b.receive_str())["shown"] == "home-beta"
    assert seen == ["home-alpha", "home-beta", "home-beta"]


async def send_bad_frames_then_good(runtime: HomieRuntime) -> list[dict[str, Any]]:
    code = runtime.front_door.issue_code("home-gamma")
    server = TestServer(runtime.web_app())
    async with TestClient(server) as client:
        creds: dict[str, Any] = await (
            await client.post(
                "/pair",
                json={"format": "homie.pair/1", "code": code, "label": "g", "parts": ["mic"]},
            )
        ).json()
        hdr = {"Authorization": f"Bearer {creds['token']}"}
        bad_frames = [
            json.dumps({"format": "homie.request/1", "request_id": "x" * 65, "text": "a"}),
            json.dumps({"format": "homie.request/1", "request_id": 7, "text": "a", "held": True}),
            json.dumps({"format": "homie.request/1", "request_id": None, "text": "a"}),
            json.dumps({"format": "homie.request/1", "request_id": "", "text": "a"}),
            json.dumps({"format": "homie.request/1", "text": "a", "held": True}),
            json.dumps({"format": "homie.hello/1", "request_id": "y" * 65, "language": 5}),
            json.dumps({"format": "homie.request/1", "request_id": "k" * 64, "text": ""}),
            '{"format": "homie.request/1", "request_id": ',
        ]
        received: list[dict[str, Any]] = []

        async def next_answer() -> dict[str, Any]:
            message = await ws.receive()
            assert message.type.name == "TEXT", f"connection broke: {message.type.name}"
            return json.loads(str(message.data))

        async with client.ws_connect("/ws", headers=hdr) as ws:
            for number, frame in enumerate(bad_frames):
                await ws.send_str(frame)
                received.append(await next_answer())
                good_id = f"good-{number}"
                await ws.send_json(
                    {"format": "homie.request/1", "request_id": good_id, "text": "a", "held": True}
                )
                received.append(await next_answer())
    return received

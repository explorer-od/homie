"""A new patch pairs with the real server and asks before any item is installed (JOU-2)."""

import asyncio
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import aiohttp

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

ROOT = Path(__file__).resolve().parent.parent.parent
HTTP_OK = 200
START_TIMEOUT_S = 10.0


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


async def _code_when_ready(base_url: str, proc: subprocess.Popen[str]) -> str:
    """Read the printed pairing code, then wait until the server answers its health check."""
    assert proc.stdout is not None
    code = ""
    while not code:
        line = await asyncio.wait_for(asyncio.to_thread(proc.stdout.readline), START_TIMEOUT_S)
        assert line, "the server stopped before printing its pairing code"
        if line.startswith("PAIRING_CODE "):
            code = dict(part.split("=", 1) for part in line.split()[1:])["code"]
    deadline = time.monotonic() + START_TIMEOUT_S
    async with aiohttp.ClientSession() as session:
        while time.monotonic() < deadline:
            try:
                async with session.get(f"{base_url}/health") as resp:
                    if resp.status == HTTP_OK:
                        return code
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(0.05)
    raise TimeoutError("the server did not start in time")


async def _journey(base_url: str, proc: subprocess.Popen[str]) -> tuple[Answer, bool]:
    code = await _code_when_ready(base_url, proc)
    pair = Pair(format="homie.pair/1", code=code, label="Hall", parts=["mic", "speaker"])
    hello = Hello(format="homie.hello/1", working_parts=["mic", "speaker"])
    request = Request(format="homie.request/1", request_id="hall-1", text="milk is over", held=True)
    async with aiohttp.ClientSession() as session:
        async with session.post(f"{base_url}/pair", json=pair.model_dump()) as resp:
            assert resp.status == HTTP_OK
            body: dict[str, Any] = await resp.json()
        headers = {"Authorization": f"Bearer {body['token']}"}
        async with session.ws_connect(f"{base_url}/ws", headers=headers) as ws:
            await ws.send_str(hello.model_dump_json())
            await ws.send_str(request.model_dump_json())
            answer = Answer.model_validate_json(await ws.receive_str())
        stranger = {"Authorization": "Bearer made-up-token"}
        try:
            async with session.ws_connect(f"{base_url}/ws", headers=stranger):
                stranger_got_in = True
        except aiohttp.WSServerHandshakeError:
            stranger_got_in = False
    return answer, stranger_got_in


def test_jou2_a_new_patch_pairs_and_hears_that_nothing_is_installed_yet(tmp_path: Path) -> None:
    port = _free_port()
    env = {
        "PATH": "",
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(tmp_path / "data"),
        "HOMIE_MASTER_KEY": "journey-master-key-0002",
        "HOMIE_MODE": "home",
    }
    proc = subprocess.Popen(
        [sys.executable, "-m", "harness.app", "--issue-code", "home-hall"],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        answer, stranger_got_in = asyncio.run(_journey(f"http://127.0.0.1:{port}", proc))
    finally:
        proc.terminate()
        proc.wait(timeout=5)
        if proc.stdout is not None:
            proc.stdout.close()
    assert (answer.request_id, answer.status) == ("hall-1", "unsupported")
    assert answer.spoken
    assert not stranger_got_in

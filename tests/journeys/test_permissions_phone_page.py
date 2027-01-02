"""Real-server journey for 006: phone subprotocol auth, Origin guard and restart (TST-1, JOU-2)."""

import asyncio
import socket
import subprocess
import sys
import time
from http import HTTPStatus
from pathlib import Path

import aiohttp

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

ROOT = Path(__file__).resolve().parent.parent.parent
HOME = "home-006-journey"
START_TIMEOUT_S = 10.0
MASTER_KEY = "journey-006-master-key-0123456789abcdef"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _write_key(tmp_path: Path) -> Path:
    key_file = tmp_path / "homie.key"
    key_file.write_text(MASTER_KEY, encoding="utf-8")
    key_file.chmod(0o600)
    return key_file


def _start_server(tmp_path: Path, port: int, key_file: Path) -> subprocess.Popen[str]:
    env = {
        "PATH": "",
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(tmp_path / "data"),
        "HOMIE_MASTER_KEY_FILE": str(key_file),
        "HOMIE_BOOTSTRAP_HOME": HOME,
        "HOMIE_ENGINE": "off",
    }
    return subprocess.Popen(
        [sys.executable, "-m", "harness.app", "--issue-code", HOME, "--approver-code", HOME],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


async def _codes_when_ready(base_url: str, proc: subprocess.Popen[str]) -> tuple[str, str]:
    """Read both patch and approver codes, then wait for /health."""
    assert proc.stdout is not None
    patch_code, approver_code = "", ""
    while not (patch_code and approver_code):
        line = await asyncio.wait_for(asyncio.to_thread(proc.stdout.readline), START_TIMEOUT_S)
        assert line, "server stopped before printing pairing codes"
        if line.startswith("PAIRING_CODE "):
            patch_code = dict(part.split("=", 1) for part in line.split()[1:])["code"]
        elif line.startswith("APPROVER_CODE "):
            approver_code = dict(part.split("=", 1) for part in line.split()[1:])["code"]
    deadline = time.monotonic() + START_TIMEOUT_S
    async with aiohttp.ClientSession() as session:
        while time.monotonic() < deadline:
            try:
                async with session.get(f"{base_url}/health") as resp:
                    if resp.status == HTTPStatus.OK:
                        return patch_code, approver_code
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(0.05)
    raise TimeoutError("server did not start in time")


async def _run_phone_and_patch(
    base_url: str, patch_code: str, approver_code: str
) -> tuple[str, str]:
    pair_phone = Pair(format="homie.pair/1", code=approver_code, label="Phone", parts=["screen"])
    pair_patch = Pair(
        format="homie.pair/1", code=patch_code, label="Kitchen", parts=["mic", "screen"]
    )
    async with aiohttp.ClientSession() as session:
        # Foreign Origin is refused before pairing or WebSocket auth.
        async with session.post(
            f"{base_url}/pair",
            json=pair_phone.model_dump(),
            headers={"Origin": "https://evil.example"},
        ) as bad:
            assert bad.status == HTTPStatus.FORBIDDEN

        async with session.post(
            f"{base_url}/pair", json=pair_phone.model_dump(), headers={"Origin": base_url}
        ) as resp:
            assert resp.status == HTTPStatus.OK
            phone_tok = str((await resp.json())["token"])

        async with session.post(f"{base_url}/pair", json=pair_patch.model_dump()) as resp:
            assert resp.status == HTTPStatus.OK
            patch_tok = str((await resp.json())["token"])

        # Phone connects over WebSocket subprotocols homie.v1 + homie.token.<tok>;
        # server echoes homie.v1 only and refuses patch requests from an approving phone.
        async with session.ws_connect(
            f"{base_url}/ws",
            protocols=("homie.v1", f"homie.token.{phone_tok}"),
            headers={"Origin": base_url},
        ) as phone_ws:
            assert phone_ws.protocol == "homie.v1"
            await phone_ws.send_str(
                Hello(format="homie.hello/1", working_parts=["screen"]).model_dump_json()
            )
            for _ in range(2):
                await phone_ws.receive_str()
            req = Request(format="homie.request/1", request_id="p-1", text="add milk", held=True)
            await phone_ws.send_str(req.model_dump_json())
            reply = Answer.model_validate_json(await phone_ws.receive_str())
            assert reply.status == "refused"

    return patch_tok, phone_tok


async def _verify_after_restart(base_url: str, phone_tok: str) -> None:
    """After real server restart on the same SQLCipher store, phone subprotocol auth still works."""
    async with (
        aiohttp.ClientSession() as session,
        session.ws_connect(
            f"{base_url}/ws",
            protocols=("homie.v1", f"homie.token.{phone_tok}"),
            headers={"Origin": base_url},
        ) as phone_ws,
    ):
        assert phone_ws.protocol == "homie.v1"
        await phone_ws.send_str(
            Hello(format="homie.hello/1", working_parts=["screen"]).model_dump_json()
        )


def test_tst1_real_server_phone_subprotocol_origin_guard_and_restart(tmp_path: Path) -> None:
    """Real CLI server enforces Origin rules, phone WS subprotocol auth and restart."""
    key_file = _write_key(tmp_path)
    port1 = _free_port()
    base1 = f"http://127.0.0.1:{port1}"
    proc1 = _start_server(tmp_path, port1, key_file)
    try:
        codes = asyncio.run(_codes_when_ready(base1, proc1))
        _patch_tok, phone_tok = asyncio.run(_run_phone_and_patch(base1, *codes))
    finally:
        proc1.terminate()
        proc1.wait(timeout=5)

    port2 = _free_port()
    base2 = f"http://127.0.0.1:{port2}"
    proc2 = _start_server(tmp_path, port2, key_file)
    try:
        asyncio.run(_codes_when_ready(base2, proc2))
        asyncio.run(_verify_after_restart(base2, phone_tok))
    finally:
        proc2.terminate()
        proc2.wait(timeout=5)

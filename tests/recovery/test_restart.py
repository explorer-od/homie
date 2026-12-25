"""Recovery and restart E2E test: paired patch and SQLCipher data survive restart (RVY-1)."""

import asyncio
import json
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
LISTS_MANIFEST = ROOT / "items" / "skills" / "lists" / "item.json"
HTTP_OK = 200

BOOT_SCRIPT = """
import json, os, sys
from pathlib import Path
from aiohttp import web
from contracts.generated.homie_item_1 import Item
from harness.app.runtime import HomieRuntime
from harness.app.settings import load_settings

settings = load_settings(os.environ)
rt = HomieRuntime(settings)
item = Item.model_validate(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
rt.registry.install("home-alpha", item)
rt.registry.switch_on("home-alpha", item.id)
code = rt.front_door.issue_code("home-alpha")
Path(sys.argv[2]).write_text(json.dumps({"code": code}), encoding="utf-8")
web.run_app(rt.web_app(), host=settings.host, port=settings.port, print=None)
"""


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _start_server(port: int, data_dir: Path, ready_file: Path) -> subprocess.Popen[bytes]:
    env = {
        "PATH": "",
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(data_dir),
        "HOMIE_MASTER_KEY": "recovery-master-key-0001",
        "HOMIE_MODE": "home",
    }
    return subprocess.Popen(
        [sys.executable, "-c", BOOT_SCRIPT, str(LISTS_MANIFEST), str(ready_file)],
        cwd=ROOT,
        env=env,
    )


async def _wait_ready(base_url: str, ready_file: Path) -> str:
    deadline = time.monotonic() + 10.0
    async with aiohttp.ClientSession() as session:
        while time.monotonic() < deadline:
            if ready_file.is_file():
                try:
                    async with session.get(f"{base_url}/health") as resp:
                        if resp.status == HTTP_OK:
                            data: dict[str, str] = json.loads(ready_file.read_text())
                            return data["code"]
                except aiohttp.ClientError:
                    pass
            await asyncio.sleep(0.05)
    raise TimeoutError("server did not become ready")


async def _send_ws(base_url: str, token: str, hello: Hello, req: Request) -> Answer:
    async with (
        aiohttp.ClientSession() as session,
        session.ws_connect(f"{base_url}/ws", headers={"Authorization": f"Bearer {token}"}) as ws,
    ):
        await ws.send_str(hello.model_dump_json())
        await ws.send_str(req.model_dump_json())
        return Answer.model_validate_json(await ws.receive_str())


async def _pair_and_write(base_url: str, ready_file: Path) -> tuple[str, str]:
    code = await _wait_ready(base_url, ready_file)
    pair = Pair(format="homie.pair/1", code=code, label="Fridge", parts=["mic", "screen", "light"])
    async with (
        aiohttp.ClientSession() as session,
        session.post(f"{base_url}/pair", json=pair.model_dump()) as resp,
    ):
        assert resp.status == HTTP_OK
        creds: dict[str, Any] = await resp.json()
    patch_id, token = str(creds["patch_id"]), str(creds["token"])
    hello = Hello(format="homie.hello/1", working_parts=["mic", "screen"])
    ans = await _send_ws(
        base_url,
        token,
        hello,
        Request(format="homie.request/1", request_id="r-1", text="Shampoo is over", held=True),
    )
    assert ans.status == "done"
    return patch_id, token


def test_rvy1_paired_patch_and_data_survive_server_restart(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    port1, ready1 = _free_port(), tmp_path / "ready1.json"
    proc1 = _start_server(port1, data_dir, ready1)
    try:
        _patch_id, token = asyncio.run(_pair_and_write(f"http://127.0.0.1:{port1}", ready1))
    finally:
        proc1.terminate()
        proc1.wait(timeout=5)

    # Restart a brand-new server process on the exact same encrypted data_dir.
    port2, ready2 = _free_port(), tmp_path / "ready2.json"
    proc2 = _start_server(port2, data_dir, ready2)
    try:
        asyncio.run(_wait_ready(f"http://127.0.0.1:{port2}", ready2))
        hello = Hello(format="homie.hello/1", working_parts=["mic", "screen"])
        after = asyncio.run(
            _send_ws(
                f"http://127.0.0.1:{port2}",
                token,
                hello,
                Request(format="homie.request/1", request_id="r-2", text="show list", held=True),
            )
        )
        assert after.status == "done"
        assert after.lines == ["Shampoo"]
    finally:
        proc2.terminate()
        proc2.wait(timeout=5)

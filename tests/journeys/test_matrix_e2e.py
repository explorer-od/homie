"""Full R13 matrix E2E: all 4 stand-ins x 3 languages x missing parts + concurrent homes."""

import asyncio
import json
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Literal

import aiohttp

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

ROOT = Path(__file__).resolve().parent.parent.parent
LISTS_MANIFEST = ROOT / "items" / "skills" / "lists" / "item.json"
HTTP_OK = 200

Part = Literal["mic", "speaker", "screen", "light", "button", "buzzer"]
Lang = Literal["en", "mr", "hi"]

PRESET_PARTS: dict[str, tuple[Part, ...]] = {
    "bathroom": ("mic", "speaker", "light"),
    "kitchen": ("mic", "speaker", "screen", "light", "button"),
    "fridge": ("mic", "screen", "light", "button"),
    "nightstand": ("mic", "speaker", "screen", "light", "buzzer"),
}

PHRASES: dict[Lang, tuple[str, str]] = {
    "en": ("{x} is over", "show list"),
    "mr": ("{x} संपला", "यादी दाखवा"),
    "hi": ("{x} खत्म हो गया", "सूची दिखाओ"),
}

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
for home in ("home-alpha", "home-beta"):
    rt.registry.install(home, item)
    rt.registry.switch_on(home, item.id)
codes = {
    "alpha": rt.front_door.issue_code("home-alpha"),
    "beta": rt.front_door.issue_code("home-beta"),
}
Path(sys.argv[2]).write_text(json.dumps(codes), encoding="utf-8")
web.run_app(rt.web_app(), host=settings.host, port=settings.port, print=None)
"""


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


async def _wait_ready(base_url: str, ready_file: Path) -> dict[str, str]:
    deadline = time.monotonic() + 10.0
    async with aiohttp.ClientSession() as session:
        while time.monotonic() < deadline:
            if ready_file.is_file():
                try:
                    async with session.get(f"{base_url}/health") as resp:
                        if resp.status == HTTP_OK:
                            data: dict[str, str] = json.loads(ready_file.read_text())
                            return data
                except aiohttp.ClientError:
                    pass
            await asyncio.sleep(0.05)
    raise TimeoutError("server did not start")


async def _exercise_matrix(
    session: aiohttp.ClientSession, base_url: str, _patch_id: str, token: str
) -> None:
    headers = {"Authorization": f"Bearer {token}"}
    async with session.ws_connect(f"{base_url}/ws", headers=headers) as ws:
        idx = 0
        for preset, parts in PRESET_PARTS.items():
            # Test with full parts and with each non-mic part removed in turn.
            variants: list[list[Part]] = [list(parts)] + [
                [p for p in parts if p != drop] for drop in parts if drop != "mic"
            ]
            for working in variants:
                for lang, (add_tpl, _list_cmd) in PHRASES.items():
                    idx += 1
                    hello = Hello(
                        format="homie.hello/1",
                        working_parts=[str(p) for p in working],
                        language=lang,
                    )
                    await ws.send_str(hello.model_dump_json())
                    word = f"{preset}-{lang}-{idx}"
                    req = Request(
                        format="homie.request/1",
                        request_id=f"m-{idx}",
                        text=add_tpl.format(x=word),
                        held=True,
                        language=lang,
                    )
                    await ws.send_str(req.model_dump_json())
                    ans = Answer.model_validate_json(await ws.receive_str())
                    assert ans.status == "done"
                    if "speaker" not in working:
                        assert ans.spoken == ""
                    if "screen" not in working:
                        assert ans.shown == ""
                    if "light" in working or "buzzer" in working:
                        assert ans.signal == "ok"


async def _run_matrix_and_concurrency(base_url: str, ready_file: Path) -> None:
    codes = await _wait_ready(base_url, ready_file)
    async with aiohttp.ClientSession() as session:
        async with session.post(
            f"{base_url}/pair",
            json=Pair(
                format="homie.pair/1", code=codes["alpha"], label="A", parts=["mic", "screen"]
            ).model_dump(),
        ) as r_a:
            creds_a: dict[str, Any] = await r_a.json()
        async with session.post(
            f"{base_url}/pair",
            json=Pair(
                format="homie.pair/1", code=codes["beta"], label="B", parts=["mic", "screen"]
            ).model_dump(),
        ) as r_b:
            creds_b: dict[str, Any] = await r_b.json()

        # Run full preset x language x missing-part matrix concurrently across two homes.
        await asyncio.gather(
            _exercise_matrix(session, base_url, str(creds_a["patch_id"]), str(creds_a["token"])),
            _exercise_matrix(session, base_url, str(creds_b["patch_id"]), str(creds_b["token"])),
        )


def test_jou1_full_matrix_four_standins_three_languages_missing_parts_concurrent_homes(
    tmp_path: Path,
) -> None:
    port, ready = _free_port(), tmp_path / "ready.json"
    env = {
        "PATH": "",
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(tmp_path / "data"),
        "HOMIE_MASTER_KEY": "matrix-master-key-0001",
        "HOMIE_MODE": "home",
    }
    proc = subprocess.Popen(
        [sys.executable, "-c", BOOT_SCRIPT, str(LISTS_MANIFEST), str(ready)],
        cwd=ROOT,
        env=env,
    )
    try:
        asyncio.run(_run_matrix_and_concurrency(f"http://127.0.0.1:{port}", ready))
    finally:
        proc.terminate()
        proc.wait(timeout=5)

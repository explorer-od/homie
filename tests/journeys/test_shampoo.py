"""Full end-to-end journey: shampoo from bathroom to fridge across two homes (JOU-1, JOU-2)."""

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

SERVER_BOOTSTRAP = """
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
    "alpha_bath": rt.front_door.issue_code("home-alpha"),
    "alpha_fridge": rt.front_door.issue_code("home-alpha"),
    "alpha_light": rt.front_door.issue_code("home-alpha"),
    "beta_kitchen": rt.front_door.issue_code("home-beta"),
}
Path(sys.argv[2]).write_text(json.dumps(codes), encoding="utf-8")
web.run_app(rt.web_app(), host=settings.host, port=settings.port, print=None)
"""


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


async def _wait_ready(base_url: str, codes_file: Path) -> dict[str, str]:
    deadline = time.monotonic() + 10.0
    async with aiohttp.ClientSession() as session:
        while time.monotonic() < deadline:
            if await asyncio.to_thread(codes_file.is_file):
                try:
                    async with session.get(f"{base_url}/health") as resp:
                        if resp.status == HTTP_OK:
                            text = await asyncio.to_thread(codes_file.read_text, encoding="utf-8")
                            data: dict[str, str] = json.loads(text)
                            return data
                except aiohttp.ClientError:
                    pass
            await asyncio.sleep(0.05)
    raise TimeoutError("harness server did not start in time")


async def _pair(session: aiohttp.ClientSession, base_url: str, msg: Pair) -> tuple[str, str]:
    async with session.post(f"{base_url}/pair", json=msg.model_dump()) as resp:
        assert resp.status == HTTP_OK
        body: dict[str, Any] = await resp.json()
        return str(body["patch_id"]), str(body["token"])


async def _ask(
    session: aiohttp.ClientSession,
    base_url: str,
    token: str,
    hello: Hello,
    req: Request,
) -> Answer:
    headers = {"Authorization": f"Bearer {token}"}
    async with session.ws_connect(f"{base_url}/ws", headers=headers) as ws:
        await ws.send_str(hello.model_dump_json())
        await ws.send_str(req.model_dump_json())
        return Answer.model_validate_json(await ws.receive_str())


async def _verify_beta_home(
    session: aiohttp.ClientSession, base_url: str, creds: dict[str, tuple[str, str]]
) -> None:
    _beta_id, beta_tok = creds["beta_kitchen"]
    beta_hi = Hello(
        format="homie.hello/1",
        working_parts=["mic", "speaker", "screen"],
        language="hi",
    )
    ans_hi = await _ask(
        session,
        base_url,
        beta_tok,
        beta_hi,
        Request(
            format="homie.request/1",
            request_id="b-1",
            text="दूध खत्म हो गया",
            held=True,
            language="hi",
        ),
    )
    assert ans_hi.status == "done"
    assert "दूध" in ans_hi.shown


async def _verify_adds(
    session: aiohttp.ClientSession, base_url: str, creds: dict[str, tuple[str, str]]
) -> None:
    _bath_id, bath_tok = creds["alpha_bath"]
    bath_en = Hello(format="homie.hello/1", working_parts=["mic", "speaker", "light"])
    ans1 = await _ask(
        session,
        base_url,
        bath_tok,
        bath_en,
        Request(format="homie.request/1", request_id="a-1", text="Shampoo is over", held=True),
    )
    assert ans1.status == "done"
    assert "Shampoo" in ans1.spoken
    assert ans1.signal == "ok"

    ans_dup = await _ask(
        session,
        base_url,
        bath_tok,
        bath_en,
        Request(format="homie.request/1", request_id="a-2", text="shampoo is over", held=True),
    )
    assert ans_dup.status == "done"
    assert "already" in ans_dup.spoken.lower()

    bath_mr = Hello(
        format="homie.hello/1",
        working_parts=["mic", "speaker", "light"],
        language="mr",
    )
    ans_mr = await _ask(
        session,
        base_url,
        bath_tok,
        bath_mr,
        Request(
            format="homie.request/1", request_id="a-3", text="साबण संपला", held=True, language="mr"
        ),
    )
    assert ans_mr.status == "done"
    assert "साबण" in ans_mr.spoken
    await _verify_beta_home(session, base_url, creds)


async def _verify_list_and_undo(
    session: aiohttp.ClientSession, base_url: str, creds: dict[str, tuple[str, str]]
) -> None:
    _bath_id, bath_tok = creds["alpha_bath"]
    _fridge_id, fridge_tok = creds["alpha_fridge"]
    _light_id, light_tok = creds["alpha_light"]

    fridge = Hello(format="homie.hello/1", working_parts=["mic", "screen", "light"])
    listed = await _ask(
        session,
        base_url,
        fridge_tok,
        fridge,
        Request(format="homie.request/1", request_id="a-4", text="show list", held=True),
    )
    assert listed.lines == ["Shampoo", "साबण"]
    assert listed.spoken == ""

    light = Hello(format="homie.hello/1", working_parts=["mic", "light"])
    ans_light = await _ask(
        session,
        base_url,
        light_tok,
        light,
        Request(format="homie.request/1", request_id="a-5", text="Paste is over", held=True),
    )
    assert ans_light.status == "done"
    assert ans_light.signal == "ok"
    assert ans_light.spoken == ""
    assert ans_light.shown == ""

    bath_en = Hello(format="homie.hello/1", working_parts=["mic", "speaker", "light"])
    ans_undo = await _ask(
        session,
        base_url,
        bath_tok,
        bath_en,
        Request(format="homie.request/1", request_id="a-6", text="Undo", held=True),
    )
    assert ans_undo.status == "done"
    after_undo = await _ask(
        session,
        base_url,
        fridge_tok,
        fridge,
        Request(format="homie.request/1", request_id="a-7", text="show list", held=True),
    )
    # The bathroom's undo takes back the bathroom's own last new entry, not the light's Paste.
    assert after_undo.lines == ["Shampoo", "Paste"]


async def _verify_two_homes(
    session: aiohttp.ClientSession, base_url: str, creds: dict[str, tuple[str, str]]
) -> None:
    await _verify_adds(session, base_url, creds)
    await _verify_list_and_undo(session, base_url, creds)


async def _run_journey(base_url: str, codes_file: Path) -> None:
    codes = await _wait_ready(base_url, codes_file)
    async with aiohttp.ClientSession() as session:
        creds = {
            "alpha_bath": await _pair(
                session,
                base_url,
                Pair(
                    format="homie.pair/1",
                    code=codes["alpha_bath"],
                    label="Bath",
                    parts=["mic", "speaker", "light"],
                ),
            ),
            "alpha_fridge": await _pair(
                session,
                base_url,
                Pair(
                    format="homie.pair/1",
                    code=codes["alpha_fridge"],
                    label="Fridge",
                    parts=["mic", "screen", "light"],
                ),
            ),
            "alpha_light": await _pair(
                session,
                base_url,
                Pair(
                    format="homie.pair/1",
                    code=codes["alpha_light"],
                    label="Light",
                    parts=["mic", "light"],
                ),
            ),
            "beta_kitchen": await _pair(
                session,
                base_url,
                Pair(
                    format="homie.pair/1",
                    code=codes["beta_kitchen"],
                    label="Kitchen",
                    parts=["mic", "speaker", "screen"],
                ),
            ),
        }
        await _verify_two_homes(session, base_url, creds)


def test_jou1_shampoo_from_bathroom_to_fridge_across_two_homes(tmp_path: Path) -> None:
    port = _free_port()
    codes_file = tmp_path / "codes.json"
    env = {
        "PATH": "",
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(tmp_path / "data"),
        "HOMIE_MASTER_KEY": "journey-master-key-0001",
        "HOMIE_MODE": "home",
    }
    proc = subprocess.Popen(
        [sys.executable, "-c", SERVER_BOOTSTRAP, str(LISTS_MANIFEST), str(codes_file)],
        cwd=ROOT,
        env=env,
    )
    try:
        asyncio.run(_run_journey(f"http://127.0.0.1:{port}", codes_file))
    finally:
        proc.terminate()
        proc.wait(timeout=5)

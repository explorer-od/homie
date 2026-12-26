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
            if await asyncio.to_thread(ready_file.is_file):
                try:
                    async with session.get(f"{base_url}/health") as resp:
                        if resp.status == HTTP_OK:
                            text = await asyncio.to_thread(ready_file.read_text, encoding="utf-8")
                            data: dict[str, str] = json.loads(text)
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


# ---- RVY-1: a write stopped part way, then a cold start with nothing installed again -------

POWER_CUT = 86
CUT_VALUE = "Detergent"
FIRST_BOOT_WITH_CUT = """
import json, os, sys
from pathlib import Path
from aiohttp import web
from contracts.generated.homie_item_1 import Item
from harness.adapters.sqlcipher import store as sqlcipher_store
from harness.app.runtime import HomieRuntime
from harness.app.settings import load_settings

manifest, ready, when, cut_value = sys.argv[1:5]
settings = load_settings(os.environ)
real = sqlcipher_store.SqlCipherStore(settings.data_dir, settings.master_key)


def _power_cut(*_args):
    os._exit(86)


class CutStore:
    def __getattr__(self, name):
        return getattr(real, name)

    def append_entry(self, home_id, request, *, deadline_s):
        if request.value != cut_value:
            return real.append_entry(home_id, request, deadline_s=deadline_s)
        if when == "inside":
            # The entry row is written; the power goes before its audit row and the commit.
            sqlcipher_store._insert_event = _power_cut
        real.append_entry(home_id, request, deadline_s=deadline_s)
        _power_cut()


rt = HomieRuntime(settings, store=CutStore())
item = Item.model_validate(json.loads(Path(manifest).read_text(encoding="utf-8")))
rt.registry.install("home-alpha", item)
rt.registry.switch_on("home-alpha", item.id)
Path(ready).write_text(json.dumps({"code": rt.front_door.issue_code("home-alpha")}))
web.run_app(rt.web_app(), host=settings.host, port=settings.port, print=None)
"""
READ_STORE = """
import json, os
from harness.app.runtime import HomieRuntime
from harness.app.settings import load_settings

rt = HomieRuntime(load_settings(os.environ))
entries = [[e.value, e.receipt_id] for e in rt.records.read("home-alpha", "shopping")]
events = [e.event_type for e in rt.records.audit_events("home-alpha")]
print(json.dumps({"entries": entries, "events": events}))
"""


def _env(port: int, data_dir: Path) -> dict[str, str]:
    return {
        "PATH": "",
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(data_dir),
        "HOMIE_MASTER_KEY": "recovery-master-key-0002",
        "HOMIE_MODE": "home",
    }


async def _wait_health(base_url: str) -> None:
    deadline = time.monotonic() + 10.0
    async with aiohttp.ClientSession() as session:
        while time.monotonic() < deadline:
            try:
                async with session.get(f"{base_url}/health") as resp:
                    if resp.status == HTTP_OK:
                        return
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(0.05)
    raise TimeoutError("server did not become ready")


def _say(text: str, request_id: str) -> Request:
    return Request(format="homie.request/1", request_id=request_id, text=text, held=True)


async def _pair_then_cut(base_url: str, ready_file: Path) -> tuple[str, str]:
    """Pair, save one entry, then lose power while saving the second."""
    code = await _wait_ready(base_url, ready_file)
    pair = Pair(format="homie.pair/1", code=code, label="Fridge", parts=["mic", "screen"])
    async with aiohttp.ClientSession() as session:
        async with session.post(f"{base_url}/pair", json=pair.model_dump()) as resp:
            assert resp.status == HTTP_OK
            creds: dict[str, Any] = await resp.json()
        headers = {"Authorization": f"Bearer {creds['token']}"}
        async with session.ws_connect(f"{base_url}/ws", headers=headers) as ws:
            await ws.send_str(_say("Shampoo is over", "r-1").model_dump_json())
            first = Answer.model_validate_json(await ws.receive_str())
            assert first.status == "done"
            await ws.send_str(_say(f"{CUT_VALUE} is over", "r-2").model_dump_json())
            cut = await ws.receive()
            assert cut.type in {aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED}
    return str(creds["patch_id"]), str(creds["token"])


async def _recover(base_url: str, token: str) -> list[Answer]:
    """After a cold start: read, retry the lost request, read, undo, read."""
    await _wait_health(base_url)
    headers = {"Authorization": f"Bearer {token}"}
    steps = [
        _say("show list", "r-3"),
        _say(f"{CUT_VALUE} is over", "r-2"),
        _say("show list", "r-4"),
        _say("undo", "r-5"),
        _say("show list", "r-6"),
    ]
    answers: list[Answer] = []
    async with (
        aiohttp.ClientSession() as session,
        session.ws_connect(f"{base_url}/ws", headers=headers) as ws,
    ):
        hello = Hello(format="homie.hello/1", working_parts=["mic", "screen"])
        await ws.send_str(hello.model_dump_json())
        for step in steps:
            await ws.send_str(step.model_dump_json())
            answers.append(Answer.model_validate_json(await ws.receive_str()))
    return answers


def _cut_and_recover(tmp_path: Path, when: str) -> tuple[str, list[Answer], dict[str, Any]]:
    data_dir = tmp_path / "data"
    port1, ready1 = _free_port(), tmp_path / "ready1.json"
    args = [str(LISTS_MANIFEST), str(ready1), when, CUT_VALUE]
    first = subprocess.Popen(
        [sys.executable, "-c", FIRST_BOOT_WITH_CUT, *args],
        cwd=ROOT,
        env=_env(port1, data_dir),
    )
    try:
        patch_id, token = asyncio.run(_pair_then_cut(f"http://127.0.0.1:{port1}", ready1))
        assert first.wait(timeout=5) == POWER_CUT
    finally:
        first.kill()
        first.wait(timeout=5)

    # A cold start of the plain program: nothing is installed, seeded or paired again.
    port2 = _free_port()
    second = subprocess.Popen(
        [sys.executable, "-m", "harness.app"], cwd=ROOT, env=_env(port2, data_dir)
    )
    try:
        answers = asyncio.run(_recover(f"http://127.0.0.1:{port2}", token))
    finally:
        second.terminate()
        second.wait(timeout=5)
    stored = subprocess.run(
        [sys.executable, "-c", READ_STORE],
        cwd=ROOT,
        env=_env(port2, data_dir),
        capture_output=True,
        check=True,
        text=True,
    )
    return patch_id, answers, json.loads(stored.stdout)


def _check_retry_and_undo(_patch_id: str, answers: list[Answer], stored: dict[str, Any]) -> None:
    _, retry, after_retry, undo, after_undo = answers
    assert retry.status == "done"
    assert retry.receipt_id
    assert after_retry.lines == ["Shampoo", CUT_VALUE]
    # Undo takes back the retried change, not the one before it.
    assert undo.status == "done"
    assert after_undo.lines == ["Shampoo"]
    [[value, receipt]] = stored["entries"]
    assert value == "Shampoo"
    assert receipt
    assert receipt != retry.receipt_id


def test_rvy1_power_cut_inside_a_write_leaves_no_entry_and_no_audit(tmp_path: Path) -> None:
    patch_id, answers, stored = _cut_and_recover(tmp_path, "inside")
    # Nothing of the cut write survives: no entry and no audit line for it.
    assert answers[0].lines == ["Shampoo"]
    _check_retry_and_undo(patch_id, answers, stored)
    assert stored["events"] == ["collection.add", "collection.add", "collection.undo"]


def test_rvy1_power_cut_after_a_write_keeps_one_entry_receipt_and_audit(
    tmp_path: Path,
) -> None:
    patch_id, answers, stored = _cut_and_recover(tmp_path, "after")
    # The write was kept although its answer was lost: once, with one audit line.
    assert answers[0].lines == ["Shampoo", CUT_VALUE]
    _check_retry_and_undo(patch_id, answers, stored)
    assert stored["events"] == [
        "collection.add",
        "collection.add",
        "collection.add",
        "collection.undo",
    ]

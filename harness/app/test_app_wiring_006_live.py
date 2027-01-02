"""Live WebSocket push, socket grant listing/stopping, and served phone page tests (006 T07)."""

import asyncio
import re
import socket
import subprocess
import sys
import time
from http import HTTPStatus
from pathlib import Path

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_grant_1 import Grant
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.app.wiring import EngineLinks
from harness.ports.clock import FakeClock
from harness.ports.engine import FakeEngine
from harness.ports.storage import FakeStore
from harness.ports.tools import FakeTools
from harness.runner.job_types import JobConfig
from harness.runner.test_jobs_support import FIND, shop_item

ROOT = Path(__file__).resolve().parent.parent.parent
HOME = "home-live-006"
MASTER = "test-master-secret-live-006-0001"
START_TIMEOUT_S = 10.0


def _engine_runtime(tmp_path: Path) -> tuple[HomieRuntime, FakeEngine]:
    (tmp_path / "data").mkdir(exist_ok=True)
    engine, tools = FakeEngine(), FakeTools()
    tools.targets["demo"] = "http://shop-a.local/mcp"
    tools.replies[("demo", "find")] = "Rs 120"
    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path / "data",
        master_key=MASTER,
        bootstrap_home=HOME,
        engine=EngineSettings(kind="fake", config=JobConfig()),
    )
    links = EngineLinks(engine=engine, tools=tools, reviewed_tools={("demo", "find"): "looks"})
    runtime = HomieRuntime(settings, store=FakeStore(), clock=FakeClock(1000.0), links=links)
    runtime.make_trial()
    runtime.registry.install(HOME, shop_item())
    runtime.registry.switch_on(HOME, "demo.shop")
    return runtime, engine


def _pair_token(
    runtime: HomieRuntime, *, approver: bool = False, label: str = "dev", parts: list[str]
) -> str:
    code = runtime.front_door.issue_code(HOME, approver=approver)
    paired = runtime.front_door.pair(
        Pair(format="homie.pair/1", code=code, label=label, parts=parts), source="127.0.0.1"
    )
    return paired.token


def test_har3_open_phone_receives_a_new_question(tmp_path: Path) -> None:
    """An already-connected approving phone immediately receives a newly waiting approval."""
    runtime, engine = _engine_runtime(tmp_path)
    phone_tok = _pair_token(runtime, approver=True, label="Phone", parts=["screen"])
    patch_tok = _pair_token(runtime, label="Kitchen", parts=["mic", "screen"])

    async def run() -> None:
        async with (
            TestClient(TestServer(runtime.web_app())) as client,
            client.ws_connect(
                "/ws", protocols=("homie.v1", f"homie.token.{phone_tok}")
            ) as phone_ws,
        ):
            await phone_ws.send_str(
                Hello(format="homie.hello/1", working_parts=["screen"]).model_dump_json()
            )
            for _ in range(2):
                await phone_ws.receive_str()
            engine.script = [[(FIND, "shampoo")], "Rs 120"]
            async with client.ws_connect(
                "/ws", headers={"Authorization": f"Bearer {patch_tok}"}
            ) as patch_ws:
                await patch_ws.send_str(
                    Hello(format="homie.hello/1", working_parts=["mic", "screen"]).model_dump_json()
                )
                req = Request(
                    format="homie.request/1",
                    request_id="req-live-1",
                    text="shampoo price",
                    held=True,
                )
                await patch_ws.send_str(req.model_dump_json())
                ans = Answer.model_validate_json(await patch_ws.receive_str())
                assert ans.status == "ask"
            pushed = await asyncio.wait_for(phone_ws.receive_str(), timeout=2.0)
            approval = Approval.model_validate_json(pushed)
            assert approval.receiver == "demo shop"

    asyncio.run(run())


def test_har3_phone_lists_and_stops_a_grant(tmp_path: Path) -> None:
    """Phone receives active grants over WebSocket and stops one over WebSocket alone."""
    runtime, engine = _engine_runtime(tmp_path)
    phone_tok = _pair_token(runtime, approver=True, label="Phone", parts=["screen"])
    patch_tok = _pair_token(runtime, label="Kitchen", parts=["mic", "screen"])

    async def ask(
        client: TestClient[web.Request, web.Application], req_id: str, text: str
    ) -> Answer:
        async with client.ws_connect("/ws", headers={"Authorization": f"Bearer {patch_tok}"}) as ws:
            await ws.send_str(
                Hello(format="homie.hello/1", working_parts=["mic", "screen"]).model_dump_json()
            )
            req = Request(format="homie.request/1", request_id=req_id, text=text, held=True)
            await ws.send_str(req.model_dump_json())
            while True:
                ans = Answer.model_validate_json(await ws.receive_str())
                if ans.request_id == req_id:
                    return ans

    async def run() -> None:
        async with TestClient(TestServer(runtime.web_app())) as client:
            engine.script = [[(FIND, "shampoo")], "Rs 120"]
            assert (await ask(client, "r1", "shampoo price")).status == "ask"
            async with client.ws_connect(
                "/ws", protocols=("homie.v1", f"homie.token.{phone_tok}")
            ) as phone_ws:
                await phone_ws.send_str(
                    Hello(format="homie.hello/1", working_parts=["screen"]).model_dump_json()
                )
                pending = Approval.model_validate_json(await phone_ws.receive_str())
                for _ in range(2):
                    await phone_ws.receive_str()
                yes_always = Approval.model_validate(
                    pending.model_dump() | {"decision": "yes", "lasts": "always"}
                )
                await phone_ws.send_str(yes_always.model_dump_json())
                assert Answer.model_validate_json(await phone_ws.receive_str()).status == "done"
            # Reconnecting phone lists active grants on hello, then stops the grant over WS.
            async with client.ws_connect(
                "/ws", protocols=("homie.v1", f"homie.token.{phone_tok}")
            ) as phone_ws2:
                await phone_ws2.send_str(
                    Hello(format="homie.hello/1", working_parts=["screen"]).model_dump_json()
                )
                raw_grant = await asyncio.wait_for(phone_ws2.receive_str(), timeout=2.0)
                for _ in range(2):
                    await phone_ws2.receive_str()
                grant = Grant.model_validate_json(raw_grant)
                assert grant.stopped is False
                stop_msg = grant.model_copy(update={"stopped": True})
                await phone_ws2.send_str(stop_msg.model_dump_json())
                stop_ans = Answer.model_validate_json(await phone_ws2.receive_str())
                assert stop_ans.status == "done"
            engine.script = [[(FIND, "soap")], "Rs 60"]
            assert (await ask(client, "r2", "soap price")).status == "ask"

    asyncio.run(run())


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_har3_started_server_serves_a_page_that_can_pair(tmp_path: Path) -> None:
    """Starting the real CLI serves index.html and every asset it names with pairing support."""
    key_file = tmp_path / "homie.key"
    key_file.write_text(MASTER, encoding="utf-8")
    key_file.chmod(0o600)
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    env = {
        "PATH": "",
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(tmp_path / "data"),
        "HOMIE_MASTER_KEY_FILE": str(key_file),
        "HOMIE_BOOTSTRAP_HOME": HOME,
        "HOMIE_ENGINE": "off",
    }
    proc = subprocess.Popen(
        [sys.executable, "-m", "harness.app", "--issue-code", HOME, "--approver-code", HOME],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:

        async def check() -> None:
            deadline = time.monotonic() + START_TIMEOUT_S
            async with aiohttp.ClientSession() as session:
                while time.monotonic() < deadline:
                    try:
                        async with session.get(f"{base}/health") as r:
                            if r.status == HTTPStatus.OK:
                                break
                    except aiohttp.ClientError:
                        await asyncio.sleep(0.05)
                async with session.get(f"{base}/") as idx:
                    assert idx.status == HTTPStatus.OK
                    assert "Content-Security-Policy" in idx.headers
                    html = await idx.text()
                assets = re.findall(r'(?:src|href)="(/[^"]+)"', html)
                assert assets, "index.html must reference at least one script/style asset"
                combined = ""
                for path in assets:
                    async with session.get(f"{base}{path}") as asset:
                        assert asset.status == HTTPStatus.OK, (
                            f"asset {path} returned {asset.status}"
                        )
                        assert "Content-Security-Policy" in asset.headers
                        combined += await asset.text()
                assert "/pair" in combined
                assert "/ws" in combined

        asyncio.run(check())
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_har3_grant_stop_refused_and_push_dedup(tmp_path: Path) -> None:
    """Refuses non-stopped or patch grant messages and deduplicates repeated live pushes."""
    runtime, engine = _engine_runtime(tmp_path)
    phone_tok = _pair_token(runtime, approver=True, label="Phone", parts=["screen"])
    patch_tok = _pair_token(runtime, label="Kitchen", parts=["mic", "screen"])

    async def run() -> None:
        async with (
            TestClient(TestServer(runtime.web_app())) as client,
            client.ws_connect(
                "/ws", protocols=("homie.v1", f"homie.token.{phone_tok}")
            ) as phone_ws,
            client.ws_connect("/ws", headers={"Authorization": f"Bearer {patch_tok}"}) as patch_ws,
        ):
            await phone_ws.send_str(
                Hello(format="homie.hello/1", working_parts=["screen"]).model_dump_json()
            )
            for _ in range(2):
                await phone_ws.receive_str()
            await patch_ws.send_str(
                Hello(format="homie.hello/1", working_parts=["mic", "screen"]).model_dump_json()
            )
            engine.script = [[(FIND, "shampoo")], "Rs 120"]
            req1 = Request(
                format="homie.request/1", request_id="r-dedup-1", text="shampoo price", held=True
            )
            await patch_ws.send_str(req1.model_dump_json())
            assert Answer.model_validate_json(await patch_ws.receive_str()).status == "ask"
            pushed = Approval.model_validate_json(
                await asyncio.wait_for(phone_ws.receive_str(), timeout=2.0)
            )
            assert pushed.receiver == "demo shop"
            # Second patch hello triggers _push_waiting while approval is already in phone_ws.seen.
            await patch_ws.send_str(
                Hello(format="homie.hello/1", working_parts=["mic", "screen"]).model_dump_json()
            )
            # Non-stopped grant message from phone is refused.
            bogus = Grant(
                format="homie.grant/1",
                grant_id="g-missing",
                patch_id="p-1",
                item_id="demo.shop",
                item_digest="d1",
                target_digest="t1",
                ability_id="demo.shop.find",
                granted_by="admin",
                granted_at=1000,
                receiver="demo shop",
                ends_at=0,
                stopped=False,
            )
            await phone_ws.send_str(bogus.model_dump_json())
            assert Answer.model_validate_json(await phone_ws.receive_str()).status == "refused"

    asyncio.run(run())

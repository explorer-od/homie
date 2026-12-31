"""Real-browser (Playwright) journeys for 006: live question, Always, Stop on page, restart."""

import asyncio
import json
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from http import HTTPStatus
from pathlib import Path

import aiohttp
from playwright.sync_api import Browser, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

ROOT = Path(__file__).resolve().parent.parent.parent
HOME = "home-006-journey"
START_TIMEOUT_S = 10.0
MASTER_KEY = "journey-006-master-key-0123456789abcdef"
TWO_HOMES = 2

_SERVER_SCRIPT = """
import json, sys
from pathlib import Path
from aiohttp import web
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.app.wiring import EngineLinks
from harness.ports.clock import FakeClock
from harness.ports.engine import FakeEngine
from harness.ports.tools import FakeTools
from harness.runner.job_types import JobConfig
from harness.runner.test_jobs_support import FIND, shop_item

data_dir, port, homes, key = (
    Path(sys.argv[1]), int(sys.argv[2]), tuple(sys.argv[3].split(",")), sys.argv[4]
)
data_dir.mkdir(exist_ok=True)
calls_file = data_dir / "tool_calls.jsonl"
engine, tools = FakeEngine(), FakeTools()
tools.targets["demo"] = "http://shop-a.local/mcp"
tools.replies[("demo", "find")] = "Rs 120"
orig_call = tools.call
def _rec_call(connection: str, tool: str, value: str, *, deadline_s: float) -> str:
    with calls_file.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"tool": tool, "value": value}) + "\\n")
    return orig_call(connection, tool, value, deadline_s=deadline_s)
tools.call = _rec_call
settings = Settings(
    host="127.0.0.1", port=port, data_dir=data_dir, master_key=key,
    bootstrap_home=homes[0], named_homes=homes[1:],
    engine=EngineSettings(kind="fake", config=JobConfig()),
)
links = EngineLinks(engine=engine, tools=tools, reviewed_tools={("demo", "find"): "looks"})
rt = HomieRuntime(settings, clock=FakeClock(1000.0), links=links)
if not rt.is_trial():
    rt.make_trial()
for h in homes:
    if not rt.registry.is_enabled(h, "demo.shop"):
        rt.registry.install(h, shop_item())
        rt.registry.switch_on(h, "demo.shop")
    p_code = rt.front_door.issue_code(h)
    a_code = rt.front_door.issue_code(h, approver=True)
    print(f"CODES {h} {p_code} {a_code}", flush=True)
orig_burst = engine.burst
def _repeat_burst(goal, perform, *, max_rounds, deadline_s):
    engine.script = [[(FIND, goal.text)], "Rs 120"] if not goal.past else ["Rs 120"]
    return orig_burst(goal, perform, max_rounds=max_rounds, deadline_s=deadline_s)
engine.burst = _repeat_burst
web.run_app(rt.web_app(), host="127.0.0.1", port=port, print=None)
"""


def _launch_browser(pw: Playwright) -> Browser:
    try:
        return pw.chromium.launch()
    except PlaywrightError:
        return pw.chromium.launch(channel="chrome")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _start_server(data_dir: Path, port: int, homes: tuple[str, ...]) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [
            sys.executable,
            "-c",
            _SERVER_SCRIPT,
            str(data_dir),
            str(port),
            ",".join(homes),
            MASTER_KEY,
        ],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


async def _wait_ready(
    base: str, proc: subprocess.Popen[str], expected_homes: int
) -> dict[str, tuple[str, str]]:
    assert proc.stdout is not None
    codes: dict[str, tuple[str, str]] = {}
    while len(codes) < expected_homes:
        line = await asyncio.wait_for(asyncio.to_thread(proc.stdout.readline), START_TIMEOUT_S)
        assert line, "server exited before emitting codes"
        if line.startswith("CODES "):
            _, home, patch_code, phone_code = line.strip().split(" ", 3)
            codes[home] = (patch_code, phone_code)
    deadline = time.monotonic() + START_TIMEOUT_S
    async with aiohttp.ClientSession() as session:
        while time.monotonic() < deadline:
            try:
                async with session.get(f"{base}/health") as resp:
                    if resp.status == HTTPStatus.OK:
                        return codes
            except aiohttp.ClientError:
                await asyncio.sleep(0.05)
    raise TimeoutError("journey server did not become healthy")


async def _pair_patch(base: str, code: str, label: str) -> str:
    msg = Pair(format="homie.pair/1", code=code, label=label, parts=["mic", "screen"])
    async with (
        aiohttp.ClientSession() as session,
        session.post(f"{base}/pair", json=msg.model_dump()) as resp,
    ):
        assert resp.status == HTTPStatus.OK
        return str((await resp.json())["token"])


async def _ask_patch(base: str, token: str, req_id: str, text: str) -> Answer:
    async with (
        aiohttp.ClientSession() as session,
        session.ws_connect(f"{base}/ws", headers={"Authorization": f"Bearer {token}"}) as ws,
    ):
        await ws.send_str(
            Hello(format="homie.hello/1", working_parts=["mic", "screen"]).model_dump_json()
        )
        req = Request(format="homie.request/1", request_id=req_id, text=text, held=True)
        await ws.send_str(req.model_dump_json())
        while True:
            ans = Answer.model_validate_json(await ws.receive_str())
            if ans.request_id == req_id:
                return ans


def _ask_patch_sync(base: str, token: str, req_id: str, text: str) -> Answer:
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, _ask_patch(base, token, req_id, text)).result()


def _recorded_values(data_dir: Path) -> list[str]:
    path = data_dir / "tool_calls.jsonl"
    if not path.exists():
        return []
    return [
        str(json.loads(line)["value"]) for line in path.read_text(encoding="utf-8").splitlines()
    ]


def _assert_fresh_card_after_restart(data_dir: Path, patch_tok: str) -> None:
    port2 = _free_port()
    base2 = f"http://127.0.0.1:{port2}"
    proc2 = _start_server(data_dir, port2, (HOME,))
    try:
        _p2, phone_code2 = asyncio.run(_wait_ready(base2, proc2, 1))[HOME]
        assert asyncio.run(_ask_patch(base2, patch_tok, "r3", "oil price")).status == "ask"
        assert _recorded_values(data_dir) == ["shampoo price", "soap price"]
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page2 = browser.new_page(viewport={"width": 390, "height": 844})
                page2.goto(f"{base2}/")
                page2.fill("#pair-code", phone_code2)
                page2.click("#pair-btn")
                page2.locator("#approvals-list").get_by_text("oil price").wait_for(timeout=5000)
                assert _recorded_values(data_dir) == ["shampoo price", "soap price"]
            finally:
                browser.close()
    finally:
        proc2.terminate()
        proc2.wait(timeout=5)


def test_tst1_person_stops_on_the_page(tmp_path: Path) -> None:
    """Real browser: exact words, Always, immediate Stop, and fresh phone card after restart."""
    data_dir = tmp_path / "stop-page"
    port1 = _free_port()
    base1 = f"http://127.0.0.1:{port1}"
    proc1 = _start_server(data_dir, port1, (HOME,))
    try:
        patch_code, phone_code = asyncio.run(_wait_ready(base1, proc1, 1))[HOME]
        patch_tok = asyncio.run(_pair_patch(base1, patch_code, "Kitchen"))
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.goto(f"{base1}/")
                page.fill("#pair-code", phone_code)
                page.click("#pair-btn")
                page.wait_for_function(
                    "() => document.getElementById('grants-list').textContent.length > 0",
                    timeout=5000,
                )
                assert _ask_patch_sync(base1, patch_tok, "r1", "shampoo price").status == "ask"
                page.locator("#approvals-list article").wait_for(state="visible", timeout=5000)
                assert "shampoo price" in (page.locator("#approvals-list").text_content() or "")
                assert _recorded_values(data_dir) == []
                page.locator('button[data-action="yes_always"]').click(timeout=5000)
                page.wait_for_function(
                    "() => !document.querySelector('#approvals-list article')", timeout=5000
                )
                assert _ask_patch_sync(base1, patch_tok, "r2", "soap price").status == "done"
                assert _recorded_values(data_dir) == ["shampoo price", "soap price"]
                stop_btn = page.locator("#grants-list button").first
                stop_btn.wait_for(state="visible", timeout=5000)
                stop_btn.click()
                page.wait_for_function(
                    "() => !document.querySelector('#grants-list article')", timeout=5000
                )
                assert _ask_patch_sync(base1, patch_tok, "r2b", "toothpaste price").status == "ask"
                assert _recorded_values(data_dir) == ["shampoo price", "soap price"]
            finally:
                browser.close()
    finally:
        proc1.terminate()
        proc1.wait(timeout=5)
    _assert_fresh_card_after_restart(data_dir, patch_tok)


def test_tst1_question_appears_on_an_open_page(tmp_path: Path) -> None:
    """Open phone page in Playwright receives a newly asked question live without reloading."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = _start_server(tmp_path / "open-page", port, (HOME,))
    try:
        patch_code, phone_code = asyncio.run(_wait_ready(base, proc, 1))[HOME]
        patch_tok = asyncio.run(_pair_patch(base, patch_code, "Kitchen"))
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                failed: list[str] = []
                page.on(
                    "response",
                    lambda r: (
                        failed.append(f"{r.status}:{r.url}")
                        if r.status >= HTTPStatus.BAD_REQUEST
                        else None
                    ),
                )
                assert page.goto(f"{base}/") is not None
                assert failed == []
                page.fill("#pair-code", phone_code)
                page.click("#pair-btn")
                page.wait_for_function(
                    "() => document.getElementById('grants-list').textContent.length > 0",
                    timeout=5000,
                )
                assert _ask_patch_sync(base, patch_tok, "r-live", "shampoo price").status == "ask"
                page.locator("#approvals-list article").wait_for(state="visible", timeout=5000)
                card = page.locator("#approvals-list").text_content() or ""
                assert "demo shop" in card
                assert "shampoo price" in card
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


async def _run_two_home_isolation(base: str, codes: dict[str, tuple[str, str]]) -> None:
    async with aiohttp.ClientSession() as session:
        patch_a = await _pair_patch(base, codes["home-a"][0], "KitA")
        patch_b = await _pair_patch(base, codes["home-b"][0], "KitB")
        p_a = Pair(format="homie.pair/1", code=codes["home-a"][1], label="PhA", parts=["screen"])
        p_b = Pair(format="homie.pair/1", code=codes["home-b"][1], label="PhB", parts=["screen"])
        async with session.post(f"{base}/pair", json=p_a.model_dump()) as r_a:
            phone_a = str((await r_a.json())["token"])
        async with session.post(f"{base}/pair", json=p_b.model_dump()) as r_b:
            phone_b = str((await r_b.json())["token"])
        assert (await _ask_patch(base, patch_a, "ra-1", "shampoo price")).status == "ask"
        async with session.ws_connect(
            f"{base}/ws",
            protocols=("homie.v1", f"homie.token.{phone_a}"),
            headers={"Origin": base},
        ) as ws_a:
            await ws_a.send_str(
                Hello(format="homie.hello/1", working_parts=["screen"]).model_dump_json()
            )
            waiting_a = Approval.model_validate_json(await ws_a.receive_str())
        assert waiting_a.receiver == "demo shop"
        async with session.ws_connect(
            f"{base}/ws",
            protocols=("homie.v1", f"homie.token.{phone_b}"),
            headers={"Origin": base},
        ) as ws_b:
            await ws_b.send_str(
                Hello(format="homie.hello/1", working_parts=["screen"]).model_dump_json()
            )
            for _ in range(2):
                await ws_b.receive_str()
            forged = Approval.model_validate(waiting_a.model_dump() | {"decision": "yes"})
            await ws_b.send_str(forged.model_dump_json())
            assert Answer.model_validate_json(await ws_b.receive_str()).status == "failed"
        assert (await _ask_patch(base, patch_b, "rb-1", "tea price")).status == "ask"


def test_tst1_foreign_browser_cannot_answer(tmp_path: Path) -> None:
    """Two homes stay isolated and a foreign phone cannot answer another home's approval."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = _start_server(tmp_path / "two-homes", port, ("home-a", "home-b"))
    try:
        codes = asyncio.run(_wait_ready(base, proc, TWO_HOMES))
        asyncio.run(_run_two_home_isolation(base, codes))
    finally:
        proc.terminate()
        proc.wait(timeout=5)

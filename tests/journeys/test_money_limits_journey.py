"""End-to-end Money & Activity journey: ₹50 cap, +₹20 top-up, exact ₹70 cap, R6 logs (007 T06)."""

import asyncio
import json
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import aiohttp
import pytest
from playwright.sync_api import Browser, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

ROOT = Path(__file__).resolve().parent.parent.parent
MASTER = "journey-money-limits-key-007"
HTTP_OK = 200
HEALTH_TIMEOUT_S = 10.0

# Single source of truth for all synthetic spoken requests across both homes (007 R6).
HOME_A_PAID_BEFORE = (
    ("m-1", "plan secret alpha"),
    ("m-2", "plan secret bravo"),
    ("m-3", "plan secret charlie"),
    ("m-4", "plan secret delta"),
    ("m-5", "plan secret echo"),
)
HOME_A_REFUSED_BEFORE = ("m-6", "plan secret foxtrot")
HOME_A_LOCAL_BEFORE = ("l-1", "milk is over")
HOME_B_BEFORE = ("o-1", "plan other golf")
HOME_A_PAID_AFTER = (
    ("m-7", "plan secret hotel"),
    ("m-8", "plan secret india"),
)
HOME_A_REFUSED_AFTER = ("m-9", "plan secret juliet")
HOME_A_LOCAL_AFTER = ("l-2", "bread is over")
HOME_B_AFTER = ("o-2", "plan other kilo")

ALL_PHRASES: tuple[str, ...] = (
    *(t for _, t in HOME_A_PAID_BEFORE),
    HOME_A_REFUSED_BEFORE[1],
    HOME_A_LOCAL_BEFORE[1],
    HOME_B_BEFORE[1],
    *(t for _, t in HOME_A_PAID_AFTER),
    HOME_A_REFUSED_AFTER[1],
    HOME_A_LOCAL_AFTER[1],
    HOME_B_AFTER[1],
)

_SERVER_SCRIPT = """
import sys
from pathlib import Path
from aiohttp import web
from contracts.generated.homie_item_1 import Item
from harness.app.engine_settings import EngineSettings
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.app.wiring import EngineLinks
from harness.ports.clock import FakeClock
from harness.ports.engine import BurstResult
from harness.runner.job_types import JobConfig

data_dir, port, key, mode = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]
data_dir.mkdir(exist_ok=True)
dispatch_file = data_dir / "dispatches.log"

class ScriptedPaidEngine:
    ERRORS = ()
    def burst(self, goal, perform, *, max_rounds, deadline_s):
        _ = (goal, perform, max_rounds, deadline_s)
        with dispatch_file.open("a", encoding="utf-8") as fh:
            fh.write("1\\n")
        return BurstResult("finished", "Engine reply", 1, 1_000_000, 1_000_000)

clock_s = 1798718400.0
settings = Settings(
    host="127.0.0.1",
    port=port,
    data_dir=data_dir,
    master_key=key,
    bootstrap_home="home-money",
    named_homes=("home-money", "home-other"),
    engine=EngineSettings(
        kind="fake",
        config=JobConfig(
            price_in_per_million=5.0, price_out_per_million=5.0, job_cost=10.0, day_cost=500.0
        ),
    ),
)
rt = HomieRuntime(
    settings,
    clock=FakeClock(clock_s),
    links=EngineLinks(engine=ScriptedPaidEngine()),
)
if mode == "boot":
    rt.make_trial()
    lists_item = Item.model_validate_json((Path.cwd() / "items/skills/lists/item.json").read_text())
    for hid in ("home-money", "home-other"):
        rt.registry.install(hid, lists_item)
        rt.registry.switch_on(hid, lists_item.id)
    p_code = rt.front_door.issue_code("home-money")
    a_code = rt.front_door.issue_code("home-money", approver=True)
    m_code = rt.front_door.issue_code("home-money", approver=False, member="asha")
    o_code = rt.front_door.issue_code("home-other")
    a_check = rt.front_door.issue_code("home-money", approver=True)
    print(f"CODES {p_code} {a_code} {m_code} {o_code} {a_check}", flush=True)
else:
    print("CODES READY", flush=True)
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


def _spawn(data_dir: Path, port: int, mode: str) -> subprocess.Popen[str]:
    return subprocess.Popen(
        [sys.executable, "-c", _SERVER_SCRIPT, str(data_dir), str(port), MASTER, mode],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _dispatch_count(data_dir: Path) -> int:
    path = data_dir / "dispatches.log"
    return len(path.read_text(encoding="utf-8").splitlines()) if path.exists() else 0


async def _wait_health(base_url: str) -> None:
    deadline = time.monotonic() + HEALTH_TIMEOUT_S
    async with aiohttp.ClientSession() as session:
        while time.monotonic() < deadline:
            try:
                async with session.get(f"{base_url}/health") as resp:
                    if resp.status == HTTP_OK:
                        return
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(0.05)
    raise TimeoutError("server did not become healthy in time")


async def _pair(base_url: str, code: str, label: str, parts: list[str]) -> str:
    pair = Pair(format="homie.pair/1", code=code, label=label, parts=parts)
    async with (
        aiohttp.ClientSession() as session,
        session.post(f"{base_url}/pair", json=pair.model_dump()) as resp,
    ):
        assert resp.status == HTTP_OK
        body: dict[str, Any] = await resp.json()
        return str(body["token"])


async def _get_activity(base_url: str, token: str) -> dict[str, Any]:
    async with (
        aiohttp.ClientSession() as session,
        session.get(f"{base_url}/activity", headers={"Authorization": f"Bearer {token}"}) as resp,
    ):
        assert resp.status == HTTP_OK
        return dict(await resp.json())


async def _ask_patch(base_url: str, token: str, request_id: str, text: str) -> Answer:
    headers = {"Authorization": f"Bearer {token}"}
    hello = Hello(format="homie.hello/1", working_parts=["mic", "speaker"])
    req = Request(format="homie.request/1", request_id=request_id, text=text, held=True)
    async with (
        aiohttp.ClientSession() as session,
        session.ws_connect(f"{base_url}/ws", headers=headers) as ws,
    ):
        await ws.send_str(hello.model_dump_json())
        await ws.send_str(req.model_dump_json())
        return Answer.model_validate_json(await ws.receive_str(timeout=5))


def _phone_topup_and_member_check(base_url: str, admin_code: str, member_code: str) -> None:
    """Verify limit banner and entries on admin phone, member refusal, and admin +₹20 top-up."""
    with sync_playwright() as pw:
        browser = _launch_browser(pw)
        try:
            member_page = browser.new_page(viewport={"width": 390, "height": 844})
            member_page.goto(f"{base_url}/")
            member_page.fill("#pair-code", member_code)
            member_page.click("#pair-btn")
            member_page.locator("#activity-summary").get_by_text("Spending limit reached").wait_for(
                timeout=5000
            )
            member_page.click("#limit-topup-btn")
            member_page.locator("#limits-status").get_by_text("Only household admins").wait_for(
                timeout=5000
            )

            admin_page = browser.new_page(viewport={"width": 390, "height": 844})
            admin_page.goto(f"{base_url}/")
            admin_page.fill("#pair-code", admin_code)
            admin_page.click("#pair-btn")
            admin_page.locator("#activity-summary").get_by_text("Spending limit reached").wait_for(
                timeout=5000
            )
            assert "10.00" in admin_page.locator("#activity-list").inner_text()
            admin_page.click("#limit-topup-btn")
            admin_page.locator("#activity-summary").get_by_text("70.00").wait_for(timeout=5000)
        finally:
            browser.close()


def _assert_r6_developer_logs(data_dir: Path, phrases: tuple[str, ...]) -> None:
    """007 R6: Developer logs record bounded engine events/costs with zero spoken words."""
    log_files = sorted((data_dir / "logs").glob("*.jsonl"))
    assert log_files, "expected FileLog JSONL output under data_dir/logs"
    lines = [line for p in log_files for line in p.read_text(encoding="utf-8").splitlines() if line]
    assert lines, "expected non-empty developer log"
    events = [json.loads(line) for line in lines]
    assert any(ev.get("event") == "engine.ended" and "cost" in ev for ev in events)
    combined = "\n".join(lines).lower()
    min_distinctive_word_len = 5
    for phrase in phrases:
        assert phrase.lower() not in combined
        last_word = phrase.split()[-1].lower()
        if len(last_word) >= min_distinctive_word_len:
            assert last_word not in combined


@pytest.mark.proves("JOU-2", kind="money")
def test_jou2_hit_50_cap_keep_lists_working_topup_20_and_hit_70_cap_after_restart(
    tmp_path: Path,
) -> None:
    """007 R1-R6 / CON-17: Exact ₹50 and ₹70 caps, zero-dispatch refusal, restart, R6 logs."""
    data_dir = tmp_path / "data"
    port1 = _free_port()
    base1 = f"http://127.0.0.1:{port1}"
    proc1 = _spawn(data_dir, port1, "boot")
    try:
        assert proc1.stdout is not None
        _, p_code, a_code, m_code, o_code, a_check = proc1.stdout.readline().strip().split()
        asyncio.run(_wait_health(base1))
        patch_tok = asyncio.run(_pair(base1, p_code, "Kitchen", ["mic", "speaker"]))
        other_tok = asyncio.run(_pair(base1, o_code, "OtherKitchen", ["mic", "speaker"]))
        admin_tok = asyncio.run(_pair(base1, a_check, "AdminCheck", ["screen"]))

        for req_id, text in HOME_A_PAID_BEFORE:
            assert asyncio.run(_ask_patch(base1, patch_tok, req_id, text)).status == "done"
        before_refusal = _dispatch_count(data_dir)
        refused = asyncio.run(_ask_patch(base1, patch_tok, *HOME_A_REFUSED_BEFORE))
        assert refused.status == "refused"
        assert "limit" in refused.spoken.lower() or "limit" in refused.shown.lower()
        assert _dispatch_count(data_dir) == before_refusal
        assert asyncio.run(_ask_patch(base1, patch_tok, *HOME_A_LOCAL_BEFORE)).status == "done"
        assert asyncio.run(_ask_patch(base1, other_tok, *HOME_B_BEFORE)).status == "done"

        _phone_topup_and_member_check(base1, a_code, m_code)
    finally:
        proc1.terminate()
        proc1.wait(timeout=5)

    # Restart on encrypted SqlCipherStore: verify persisted ₹50 spent + ₹20 top-up = ₹70 cap.
    port2 = _free_port()
    base2 = f"http://127.0.0.1:{port2}"
    proc2 = _spawn(data_dir, port2, "restart")
    try:
        assert proc2.stdout is not None
        assert "READY" in proc2.stdout.readline()
        asyncio.run(_wait_health(base2))
        snap_before = asyncio.run(_get_activity(base2, admin_tok))
        assert (snap_before["spent_today_inr"], snap_before["topup_today_inr"]) == (50.0, 20.0)

        for req_id, text in HOME_A_PAID_AFTER:
            assert asyncio.run(_ask_patch(base2, patch_tok, req_id, text)).status == "done"
        before_second_refusal = _dispatch_count(data_dir)
        assert asyncio.run(_ask_patch(base2, patch_tok, *HOME_A_REFUSED_AFTER)).status == "refused"
        assert _dispatch_count(data_dir) == before_second_refusal
        snap_after = asyncio.run(_get_activity(base2, admin_tok))
        assert (snap_after["spent_today_inr"], snap_after["limit_reached"]) == (70.0, True)
        assert asyncio.run(_ask_patch(base2, patch_tok, *HOME_A_LOCAL_AFTER)).status == "done"
        assert asyncio.run(_ask_patch(base2, other_tok, *HOME_B_AFTER)).status == "done"
    finally:
        proc2.terminate()
        proc2.wait(timeout=5)

    _assert_r6_developer_logs(data_dir, ALL_PHRASES)

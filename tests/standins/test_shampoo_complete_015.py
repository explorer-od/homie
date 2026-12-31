"""End-to-end 015 journey: VerifiedCartTools, once-only cart gate, 2 homes, 2 members, restart."""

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
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from tests.standins.shampoo_server_015 import SERVER_SCRIPT

ROOT = Path(__file__).resolve().parent.parent.parent
HOME_A, HOME_B = "home-alpha-015", "home-beta-015"
MASTER = "test-master-secret-complete-015-01"
START_TIMEOUT_S = 10.0
TWO_HOMES = 2
FOUR_PRESETS = (
    ("bathroom", ["mic", "speaker", "light"]),
    ("kitchen", ["mic", "speaker", "screen", "light", "button"]),
    ("fridge", ["mic", "screen", "light", "button"]),
    ("nightstand", ["mic", "speaker", "screen", "light", "buzzer"]),
)


def launch_browser(pw: Playwright) -> Browser:
    """Launch headless Chromium (falling back to system Chrome if needed)."""
    try:
        return pw.chromium.launch()
    except PlaywrightError:
        return pw.chromium.launch(channel="chrome")


def free_port() -> int:
    """Allocate a free local TCP port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def start_server(
    data_dir: Path, port: int, homes: tuple[str, ...], *, lie: bool = False
) -> subprocess.Popen[str]:
    """Start the real Homie server with per-home VerifiedCartTools."""
    cmd = [sys.executable, "-c", SERVER_SCRIPT, str(data_dir), str(port), ",".join(homes), MASTER]
    if lie:
        cmd.append("lie")
    return subprocess.Popen(
        cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )


def read_codes(
    proc: subprocess.Popen[str], count: int
) -> dict[str, tuple[list[str], str, str, str]]:
    """Read pairing codes emitted by the real server."""
    assert proc.stdout is not None
    codes: dict[str, tuple[list[str], str, str, str]] = {}
    deadline = time.monotonic() + START_TIMEOUT_S
    while len(codes) < count and time.monotonic() < deadline:
        line = proc.stdout.readline()
        if line.startswith("CODES "):
            _, home, p_raw, asha_c, ravi_c, admin_c = line.strip().split(" ")
            codes[home] = (p_raw.split(","), asha_c, ravi_c, admin_c)
    assert len(codes) == count
    time.sleep(0.3)
    return codes


async def pair_patch(base: str, code: str, label: str, parts: list[str]) -> str:
    """Pair one physical patch proxy over HTTP."""
    async with aiohttp.ClientSession() as session:
        msg = Pair(format="homie.pair/1", code=code, label=label, parts=parts)
        async with session.post(f"{base}/pair", json=msg.model_dump()) as resp:
            assert resp.status == HTTPStatus.OK
            return str((await resp.json())["token"])


async def send_patch_request(
    base: str, tok: str, parts: list[str], req_id: str, text: str
) -> Answer:
    """Send one request over WebSocket from a paired patch proxy."""
    async with (
        aiohttp.ClientSession() as session,
        session.ws_connect(f"{base}/ws", headers={"Authorization": f"Bearer {tok}"}) as ws,
    ):
        await ws.send_str(Hello(format="homie.hello/1", working_parts=parts).model_dump_json())
        req = Request(
            format="homie.request/1", request_id=req_id, text=text, language="en", held=True
        )
        await ws.send_str(req.model_dump_json())
        return Answer.model_validate_json(await ws.receive_str())


def cart_qty(data_dir: Path, home: str, sku: str) -> int:
    """Read persisted cart quantity for ``home`` and ``sku``."""
    state = json.loads((data_dir / "shop_state.json").read_text(encoding="utf-8"))
    for row in state["carts"][f"acct-{home}"]:
        if row["sku"] == sku:
            return int(row["quantity"])
    return 0


def _pair_and_expect_empty(browser: Browser, base: str, code: str) -> None:
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.goto(f"{base}/")
    page.fill("#pair-code", code)
    page.click("#pair-btn")
    page.locator("#approvals-list").get_by_text("Nothing waiting right now.").wait_for(timeout=5000)


def _verify_members_in_browser(
    browser: Browser,
    base: str,
    member_codes: tuple[str, str],
    nightstand_token: str,
    pool: ThreadPoolExecutor,
) -> None:
    asha_c, ravi_c = member_codes
    asha_page = browser.new_page(viewport={"width": 390, "height": 844})
    asha_page.goto(f"{base}/")
    asha_page.fill("#pair-code", asha_c)
    asha_page.click("#pair-btn")
    asha_page.locator("#approvals-list").get_by_text("Nothing waiting right now.").wait_for(
        timeout=5000
    )
    asha_page.locator("#settings-list").get_by_text("300s").wait_for(timeout=5000)
    asha_page.select_option("#setting-scope", "personal")
    asha_page.fill("#setting-slot", "shopping")
    asha_page.fill("#setting-ref", "cart.asha")
    asha_page.click("#setting-save-btn")
    asha_page.locator("#settings-list").get_by_text("cart.asha").wait_for(timeout=5000)

    ravi_page = browser.new_page(viewport={"width": 390, "height": 844})
    ravi_page.goto(f"{base}/")
    ravi_page.fill("#pair-code", ravi_c)
    ravi_page.click("#pair-btn")
    ravi_page.locator("#approvals-list").get_by_text("Nothing waiting right now.").wait_for(
        timeout=5000
    )
    assert "cart.asha" not in ravi_page.locator("#settings-list").inner_text()
    ravi_ans = pool.submit(
        asyncio.run,
        send_patch_request(base, nightstand_token, FOUR_PRESETS[3][1], "r-ravi-1", "shampoo 200ml"),
    ).result()
    assert ravi_ans.status == "ask"
    ravi_page.locator("#approvals-list button[data-action='no']").wait_for(timeout=5000)
    assert "Nothing waiting right now." in asha_page.locator("#approvals-list").inner_text()
    ravi_page.locator("#approvals-list button[data-action='no']").click()
    ravi_page.locator("#approvals-list").get_by_text("Nothing waiting right now.").wait_for(
        timeout=5000
    )
    asha_page.close()
    ravi_page.close()


def _verify_phones_in_browser(
    base: str,
    data_dir: Path,
    phone_codes: tuple[str, str, str, str],
    tokens_a: dict[str, str],
    pool: ThreadPoolExecutor,
) -> None:
    admin_c, b_admin_c, asha_c, ravi_c = phone_codes
    with sync_playwright() as pw:
        browser = launch_browser(pw)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(f"{base}/")
            page.fill("#pair-code", admin_c)
            page.click("#pair-btn")
            page.locator("#approvals-list button[data-action='yes_once']").wait_for(timeout=5000)
            # Step 1: approve search/quote disclosure (shows outbound query).
            assert "shampoo 200ml" in page.locator("#approvals-list").inner_text()
            page.locator("#approvals-list button[data-action='yes_once']").click()
            # Step 2: once-only cart card shows verified account/address/item/price/cart.
            page.locator("#approvals-list").get_by_text("Herbal Shampoo 200ml").wait_for(
                timeout=5000
            )
            card_text = page.locator("#approvals-list").inner_text()
            for expected in (
                f"acct-{HOME_A}",
                f"addr-acct-{HOME_A}",
                "Herbal Shampoo 200ml",
                "Rs 180",
                "sku-milk-1l x1",
            ):
                assert expected in card_text
            assert page.locator("#approvals-list button[data-action='yes_always']").count() == 0
            assert page.locator("#approvals-list button[data-action='yes_until']").count() == 0

            _pair_and_expect_empty(browser, base, b_admin_c)
            _verify_members_in_browser(
                browser, base, (asha_c, ravi_c), tokens_a["nightstand"], pool
            )

            page.locator("#approvals-list button[data-action='yes_once']").click()
            page.locator("#approvals-list").get_by_text("Nothing waiting right now.").wait_for(
                timeout=5000
            )
            assert cart_qty(data_dir, HOME_A, "sku-shampoo-200") == 1
            assert cart_qty(data_dir, HOME_A, "sku-milk-1l") == 1
            assert cart_qty(data_dir, HOME_B, "sku-shampoo-200") == 0

            # Exercise the other three paired presets (kitchen, fridge, nightstand).
            for idx, (preset, parts) in enumerate(FOUR_PRESETS[1:], start=2):
                ans = pool.submit(
                    asyncio.run,
                    send_patch_request(
                        base, tokens_a[preset], parts, f"r-sh-{idx}", f"shampoo from {preset}"
                    ),
                ).result()
                assert ans.status == "ask"
            assert cart_qty(data_dir, HOME_A, "sku-shampoo-200") == 1
        finally:
            browser.close()


def _verify_after_restart(
    data_dir: Path, tok_a_bath: str, tok_b: str, pool: ThreadPoolExecutor
) -> None:
    port2 = free_port()
    base2 = f"http://127.0.0.1:{port2}"
    proc2 = start_server(data_dir, port2, (HOME_A, HOME_B))
    try:
        read_codes(proc2, TWO_HOMES)
        assert cart_qty(data_dir, HOME_A, "sku-shampoo-200") == 1
        assert cart_qty(data_dir, HOME_B, "sku-shampoo-200") == 0
        dup = pool.submit(
            asyncio.run,
            send_patch_request(base2, tok_a_bath, FOUR_PRESETS[0][1], "r-sh-1", "shampoo 200ml"),
        ).result()
        assert dup.status == "done"
        assert cart_qty(data_dir, HOME_A, "sku-shampoo-200") == 1
        ans_b = pool.submit(
            asyncio.run, send_patch_request(base2, tok_b, FOUR_PRESETS[0][1], "r-b-1", "shampoo")
        ).result()
        assert ans_b.status == "ask"
        calls = [
            json.loads(ln)["tool"]
            for ln in (data_dir / "shop_calls.jsonl").read_text().splitlines()
        ]
        assert calls.count("add_to_cart") == 1
        assert "read_context" in calls
        assert "read_cart" in calls
    finally:
        proc2.terminate()
        proc2.wait(timeout=5)


def test_tst1_cart_journey_once_only_details_members_homes_and_restart(tmp_path: Path) -> None:
    """Two homes with distinct carts, 4 acting patches, 2 members, once-only card, and restart."""
    data_dir = tmp_path / "data"
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    proc = start_server(data_dir, port, (HOME_A, HOME_B))
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            codes = read_codes(proc, TWO_HOMES)
            a_patches, asha_c, ravi_c, admin_c = codes[HOME_A]
            b_patches, _b_asha, _b_ravi, b_admin_c = codes[HOME_B]
            tokens_a = {
                name: pool.submit(asyncio.run, pair_patch(base, a_patches[i], name, parts)).result()
                for i, (name, parts) in enumerate(FOUR_PRESETS)
            }
            tok_b = pool.submit(
                asyncio.run, pair_patch(base, b_patches[0], "bathroom", FOUR_PRESETS[0][1])
            ).result()
            ans1 = pool.submit(
                asyncio.run,
                send_patch_request(
                    base, tokens_a["bathroom"], FOUR_PRESETS[0][1], "r-sh-1", "shampoo 200ml"
                ),
            ).result()
            assert ans1.status == "ask"
            assert cart_qty(data_dir, HOME_A, "sku-shampoo-200") == 0
            _verify_phones_in_browser(
                base, data_dir, (admin_c, b_admin_c, asha_c, ravi_c), tokens_a, pool
            )
        finally:
            proc.terminate()
            proc.wait(timeout=5)
        _verify_after_restart(data_dir, tokens_a["bathroom"], tok_b, pool)

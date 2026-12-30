"""Pack-size grouping separator guard journeys for 015 T09 (TST-1, R7, R8)."""

import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from playwright.sync_api import sync_playwright

from tests.standins.test_shampoo_complete_015 import (
    FOUR_PRESETS,
    HOME_A,
    cart_qty,
    free_port,
    launch_browser,
    pair_patch,
    read_codes,
    send_patch_request,
    start_server,
)


def _logged_tools(data_dir: Path) -> list[str]:
    log_path = data_dir / "shop_calls.jsonl"
    if not log_path.exists():
        return []
    return [
        str(json.loads(line)["tool"]) for line in log_path.read_text(encoding="utf-8").splitlines()
    ]


def _assert_ambiguous_pack(tmp_path: Path, req_id: str, text: str) -> None:
    data_dir = tmp_path / req_id
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    proc = start_server(data_dir, port, (HOME_A,))
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            a_patches, _asha_c, _ravi_c, admin_c = read_codes(proc, 1)[HOME_A]
            tok = pool.submit(
                asyncio.run, pair_patch(base, a_patches[0], "bathroom", FOUR_PRESETS[0][1])
            ).result()
            ans = pool.submit(
                asyncio.run,
                send_patch_request(base, tok, FOUR_PRESETS[0][1], req_id, text),
            ).result()
            assert ans.status == "ask"
            with sync_playwright() as pw:
                browser = launch_browser(pw)
                try:
                    page = browser.new_page(viewport={"width": 390, "height": 844})
                    page.goto(f"{base}/")
                    page.fill("#pair-code", admin_c)
                    page.click("#pair-btn")
                    page.locator("#approvals-list button[data-action='yes_once']").wait_for(
                        timeout=5000
                    )
                    page.locator("#approvals-list button[data-action='yes_once']").click()
                    page.locator("#status-banner").get_by_text("200ml or 400ml").wait_for(
                        timeout=5000
                    )
                finally:
                    browser.close()
            assert "add_to_cart" not in _logged_tools(data_dir)
            assert cart_qty(data_dir, HOME_A, "sku-shampoo-200") == 0
        finally:
            proc.terminate()
            proc.wait(timeout=5)


def test_tst1_space_and_nbsp_grouped_1200ml_never_matches_200ml(tmp_path: Path) -> None:
    """'1 200ml' and narrow NBSP '1\u202f200ml' ask which pack with zero cart writes."""
    _assert_ambiguous_pack(tmp_path, "r-space-1200", "shampoo 1 200ml")
    _assert_ambiguous_pack(tmp_path, "r-nbsp-1200", "shampoo 1\u202f200ml")

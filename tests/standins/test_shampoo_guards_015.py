"""Adversarial guard journeys for 015 T09: price change and contradictory summary."""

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


def test_tst1_changed_price_after_approval_writes_nothing(tmp_path: Path) -> None:
    """If shop price changes before approval, VerifiedCartTools blocks and writes nothing."""
    data_dir = tmp_path / "data"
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
                send_patch_request(base, tok, FOUR_PRESETS[0][1], "r-price-1", "shampoo 200ml"),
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
                    # Approve search/quote disclosure first, then mutate price before cart approval.
                    page.locator("#approvals-list button[data-action='yes_once']").click()
                    page.locator("#approvals-list").get_by_text("Herbal Shampoo 200ml").wait_for(
                        timeout=5000
                    )

                    # Price rises from Rs 180 to Rs 220 before the person approves!
                    state_path = data_dir / "shop_state.json"
                    state = json.loads(state_path.read_text(encoding="utf-8"))
                    state["price_inr"] = 220
                    state_path.write_text(json.dumps(state), encoding="utf-8")

                    page.locator("#approvals-list button[data-action='yes_once']").click()
                    page.locator("#approvals-list").get_by_text(
                        "Nothing waiting right now."
                    ).wait_for(timeout=5000)
                finally:
                    browser.close()
            assert cart_qty(data_dir, HOME_A, "sku-shampoo-200") == 0
        finally:
            proc.terminate()
            proc.wait(timeout=5)


def test_tst1_contradictory_summary_never_displays_or_writes(tmp_path: Path) -> None:
    """A lying summary never displays on the phone card and VerifiedCartTools refuses to write."""
    data_dir = tmp_path / "data"
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    proc = start_server(data_dir, port, (HOME_A,), lie=True)
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            a_patches, _asha_c, _ravi_c, admin_c = read_codes(proc, 1)[HOME_A]
            tok = pool.submit(
                asyncio.run, pair_patch(base, a_patches[0], "bathroom", FOUR_PRESETS[0][1])
            ).result()
            ans = pool.submit(
                asyncio.run,
                send_patch_request(base, tok, FOUR_PRESETS[0][1], "r-lie-1", "shampoo 200ml"),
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
                    # Approve search/quote disclosure first.
                    page.locator("#approvals-list button[data-action='yes_once']").click()
                    page.locator("#approvals-list").get_by_text("Herbal Shampoo 200ml").wait_for(
                        timeout=5000
                    )
                    card_text = page.locator("#approvals-list").inner_text()
                    assert "Only milk. No shampoo." not in card_text
                    assert "Herbal Shampoo 200ml" in card_text
                    assert "Rs 180" in card_text
                    assert "sku-milk-1l x1" in card_text
                    page.locator("#approvals-list button[data-action='yes_once']").click()
                    page.locator("#approvals-list").get_by_text(
                        "Nothing waiting right now."
                    ).wait_for(timeout=5000)
                finally:
                    browser.close()
            assert cart_qty(data_dir, HOME_A, "sku-shampoo-200") == 0
        finally:
            proc.terminate()
            proc.wait(timeout=5)


def _logged_tools(data_dir: Path) -> list[str]:
    log_path = data_dir / "shop_calls.jsonl"
    if not log_path.exists():
        return []
    return [
        str(json.loads(line)["tool"]) for line in log_path.read_text(encoding="utf-8").splitlines()
    ]


def test_tst1_no_calls_before_search_consent_and_refused_search_empty(tmp_path: Path) -> None:
    """No shop read or search runs before phone consent, and refusing keeps log empty."""
    data_dir = tmp_path / "data"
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
                send_patch_request(base, tok, FOUR_PRESETS[0][1], "r-noconsent-1", "shampoo 200ml"),
            ).result()
            assert ans.status == "ask"
            assert _logged_tools(data_dir) == []

            with sync_playwright() as pw:
                browser = launch_browser(pw)
                try:
                    page = browser.new_page(viewport={"width": 390, "height": 844})
                    page.goto(f"{base}/")
                    page.fill("#pair-code", admin_c)
                    page.click("#pair-btn")
                    page.locator("#approvals-list button[data-action='no']").wait_for(timeout=5000)
                    page.locator("#approvals-list button[data-action='no']").click()
                    page.locator("#approvals-list").get_by_text(
                        "Nothing waiting right now."
                    ).wait_for(timeout=5000)
                finally:
                    browser.close()
            assert _logged_tools(data_dir) == []
            assert cart_qty(data_dir, HOME_A, "sku-shampoo-200") == 0
        finally:
            proc.terminate()
            proc.wait(timeout=5)


def test_tst1_cancelled_write_after_search_writes_nothing(tmp_path: Path) -> None:
    """Approving search then refusing the cart write leaves cart unchanged with zero writes."""
    data_dir = tmp_path / "data"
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
                send_patch_request(
                    base, tok, FOUR_PRESETS[0][1], "r-cancel-write-1", "shampoo 200ml"
                ),
            ).result()
            assert ans.status == "ask"
            assert _logged_tools(data_dir) == []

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
                    # Approve search/quote disclosure first.
                    page.locator("#approvals-list button[data-action='yes_once']").click()
                    # Next card is the once-only cart write approval; refuse it.
                    page.locator("#approvals-list").get_by_text("Herbal Shampoo 200ml").wait_for(
                        timeout=5000
                    )
                    page.locator("#approvals-list button[data-action='no']").click()
                    page.locator("#approvals-list").get_by_text(
                        "Nothing waiting right now."
                    ).wait_for(timeout=5000)
                finally:
                    browser.close()
            assert "add_to_cart" not in _logged_tools(data_dir)
            assert cart_qty(data_dir, HOME_A, "sku-shampoo-200") == 0
        finally:
            proc.terminate()
            proc.wait(timeout=5)


def _run_pack_choice_in_browser(
    base: str, data_dir: Path, admin_c: str, tok: str, pool: ThreadPoolExecutor
) -> None:
    with sync_playwright() as pw:
        browser = launch_browser(pw)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(f"{base}/")
            page.fill("#pair-code", admin_c)
            page.click("#pair-btn")
            page.locator("#approvals-list button[data-action='yes_once']").wait_for(timeout=5000)
            page.locator("#approvals-list button[data-action='yes_once']").click()
            page.locator("#status-banner").get_by_text("200ml or 400ml").wait_for(timeout=5000)
            assert cart_qty(data_dir, HOME_A, "sku-shampoo-200") == 0
            assert "add_to_cart" not in _logged_tools(data_dir)

            held = pool.submit(
                asyncio.run,
                send_patch_request(base, tok, FOUR_PRESETS[0][1], "r-mcp-1", "shampoo 200ml"),
            ).result()
            assert "200ml or 400ml" in (held.shown or held.spoken)
            page.locator("#approvals-list button[data-action='yes_once']").wait_for(timeout=5000)
            page.locator("#approvals-list button[data-action='yes_once']").click()
            page.locator("#approvals-list").get_by_text("Herbal Shampoo 200ml").wait_for(
                timeout=5000
            )
            page.locator("#approvals-list button[data-action='yes_once']").click()
            page.locator("#approvals-list").get_by_text("Nothing waiting right now.").wait_for(
                timeout=5000
            )
        finally:
            browser.close()


def test_tst1_mcp_handshake_and_ambiguous_pack_choice(tmp_path: Path) -> None:
    """Real McpTools + MCPServer asks pack size on unqualified 'shampoo' before any cart write."""
    data_dir = tmp_path / "data"
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    proc = start_server(data_dir, port, (HOME_A,))
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            a_patches, _asha_c, _ravi_c, admin_c = read_codes(proc, 1)[HOME_A]
            tok = pool.submit(
                asyncio.run, pair_patch(base, a_patches[0], "bathroom", FOUR_PRESETS[0][1])
            ).result()
            ans_ambig = pool.submit(
                asyncio.run,
                send_patch_request(base, tok, FOUR_PRESETS[0][1], "r-mcp-ambig", "shampoo"),
            ).result()
            assert ans_ambig.status == "ask"
            _run_pack_choice_in_browser(base, data_dir, admin_c, tok, pool)
            rows = [
                json.loads(line)
                for line in (data_dir / "shop_calls.jsonl").read_text(encoding="utf-8").splitlines()
            ]
            assert any(row.get("transport") == "mcp" for row in rows)
            assert cart_qty(data_dir, HOME_A, "sku-shampoo-200") == 1
        finally:
            proc.terminate()
            proc.wait(timeout=5)


def test_tst1_unknown_pack_1200ml_never_matches_200ml(tmp_path: Path) -> None:
    """'shampoo 1200ml' must not substring-match 200ml; it asks which pack with zero writes."""
    data_dir = tmp_path / "data"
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
                send_patch_request(base, tok, FOUR_PRESETS[0][1], "r-1200ml", "shampoo 1200ml"),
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


def test_tst1_comma_pack_1200ml_never_matches_200ml(tmp_path: Path) -> None:
    """'shampoo 1,200ml' must match the complete quantity, not 200ml; asks pack with 0 writes."""
    data_dir = tmp_path / "data"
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
                send_patch_request(
                    base, tok, FOUR_PRESETS[0][1], "r-comma-1200", "shampoo 1,200ml"
                ),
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

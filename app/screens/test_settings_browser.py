"""Playwright browser tests for visible phone settings edit and reset controls (015 T07)."""

import socket
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import Browser, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from app.screens.test_settings_view import MASTER, MEMBER_SERVER, ROOT


def _launch_browser(pw: Playwright) -> Browser:
    try:
        return pw.chromium.launch()
    except PlaywrightError:
        return pw.chromium.launch(channel="chrome")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def test_scr1_member_edits_and_resets_from_visible_controls(tmp_path: Path) -> None:
    """Real Playwright browser edits and resets personal settings using visible UI controls."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", MEMBER_SERVER, str(tmp_path / "data"), str(port), MASTER],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None
        parts = proc.stdout.readline().strip().split()
        code1, code2 = parts[1], parts[2]
        time.sleep(0.3)
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.goto(f"{base}/")
                page.fill("#pair-code", code1)
                page.click("#pair-btn")
                page.locator("#settings-list").get_by_text("list.family").wait_for(timeout=5000)

                # Edit personal override via visible inputs + button (no page.evaluate).
                page.fill("#setting-slot", "shopping")
                page.fill("#setting-ref", "cart.asha")
                page.click("#setting-save-btn")
                page.locator("#settings-list").get_by_text("cart.asha").wait_for(timeout=5000)

                # Reload and re-pair -> persisted override + language/session sources visible.
                page.reload()
                page.fill("#pair-code", code2)
                page.click("#pair-btn")
                page.locator("#settings-list").get_by_text("cart.asha").wait_for(timeout=5000)
                shown = page.locator("#settings-list").inner_text()
                assert "Personal" in shown
                assert "Language:" in shown

                # Reset via visible Reset button -> falls back to Family default.
                page.locator("#settings-list button[data-action='reset_slot']").click()
                page.locator("#settings-list").get_by_text("list.family").wait_for(timeout=5000)
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_scr1_failed_switch_clears_draft(tmp_path: Path) -> None:
    """Entering a private draft then attempting a failed phone switch blanks both input fields."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", MEMBER_SERVER, str(tmp_path / "data"), str(port), MASTER],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None
        code1 = proc.stdout.readline().strip().split()[1]
        time.sleep(0.3)
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.goto(f"{base}/")
                page.fill("#pair-code", code1)
                page.click("#pair-btn")
                page.locator("#settings-list").get_by_text("list.family").wait_for(timeout=5000)

                page.fill("#setting-slot", "shopping")
                page.fill("#setting-ref", "cart.asha")
                page.fill("#pair-code", "INVALID-CODE")
                page.click("#pair-btn")
                page.locator("#status-banner").get_by_text("Offline").wait_for(timeout=5000)
                assert page.input_value("#setting-slot") == ""
                assert page.input_value("#setting-ref") == ""
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)

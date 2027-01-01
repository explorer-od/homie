"""Playwright tests for localStorage phone pairing persistence and Sign Out (018 T01, R1)."""

import socket
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import Browser, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

ROOT = Path(__file__).resolve().parent.parent.parent
MASTER = "test-master-secret-pairing-018-1"

_PAIR_SERVER = """
import sys
from pathlib import Path
from aiohttp import web
from contracts.generated.homie_activity_1 import ActivityEntriesItem
from harness.app.engine_settings import EngineSettings
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.activity import ActivityLedger
from harness.runner.job_types import JobConfig

data_dir, port, key = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
data_dir.mkdir(exist_ok=True)
clock_s = 1798718400.0
settings = Settings(
    host="127.0.0.1", port=port, data_dir=data_dir, master_key=key,
    bootstrap_home="home-pair", engine=EngineSettings(kind="off", config=JobConfig()),
)
rt = HomieRuntime(settings, store=FakeStore(), clock=FakeClock(clock_s))
ActivityLedger(rt.records, "home-pair").record_entry(
    "2026-12-31",
    ActivityEntriesItem(
        entry_id="p-1", timestamp=int(clock_s), summary="Reload survived", cost_inr=5.0,
        estimated=False, words="",
    ),
    owner="admin",
)
code1 = rt.front_door.issue_code("home-pair", approver=True)
print(f"CODE {code1}", flush=True)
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


def test_scr1_phone_stays_paired_on_reload_clears_code_and_signs_out(tmp_path: Path) -> None:
    """018 R1: Pairing clears code input, persists across reload, and Sign Out purges token."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", _PAIR_SERVER, str(tmp_path / "data"), str(port), MASTER],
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
                page.locator("#activity-list").get_by_text("Reload survived").wait_for(timeout=5000)
                assert page.input_value("#pair-code") == ""
                assert page.input_value("#pair-code") == ""
                assert page.evaluate(
                    "() => Boolean(window.localStorage.getItem('homie_phone_token'))"
                )

                # Reloading the tab keeps the phone paired and reconnects automatically.
                page.reload()
                page.locator("#activity-list").get_by_text("Reload survived").wait_for(timeout=5000)

                # Explicit Sign Out / Forget purges localStorage and clears private UI state.
                page.click("#sign-out-btn")
                page.locator("#status-banner").get_by_text("Offline").wait_for(timeout=5000)
                assert page.evaluate(
                    "() => window.localStorage.getItem('homie_phone_token') === null"
                )
                assert "Reload survived" not in page.locator("#activity-list").inner_text()

                # Reload after Sign Out stays unpaired.
                page.reload()
                assert page.evaluate(
                    "() => window.localStorage.getItem('homie_phone_token') === null"
                )
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_scr1_signing_out_in_one_tab_clears_private_activity_in_second_tab(
    tmp_path: Path,
) -> None:
    """018 R1: Sign Out in Tab A immediately disconnects Tab B and clears its private UI."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", _PAIR_SERVER, str(tmp_path / "data"), str(port), MASTER],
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
                context = browser.new_context(viewport={"width": 390, "height": 844})
                tab_a = context.new_page()
                tab_a.goto(f"{base}/")
                tab_a.fill("#pair-code", code1)
                tab_a.click("#pair-btn")
                tab_a.locator("#activity-list").get_by_text("Reload survived").wait_for(
                    timeout=5000
                )

                # Open second tab sharing the same origin localStorage.
                tab_b = context.new_page()
                tab_b.goto(f"{base}/")
                tab_b.locator("#activity-list").get_by_text("Reload survived").wait_for(
                    timeout=5000
                )

                # Sign out in Tab A -> Tab B must drop offline and clear private activity.
                tab_a.click("#sign-out-btn")
                tab_b.locator("#status-banner").get_by_text("Offline").wait_for(timeout=5000)
                assert "Reload survived" not in tab_b.locator("#activity-list").inner_text()
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_scr1_sign_out_shows_error_when_storage_clear_and_overwrite_both_fail(
    tmp_path: Path,
) -> None:
    """018 R1: Locked localStorage on Sign Out shows an error instead of ordinary Offline."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", _PAIR_SERVER, str(tmp_path / "data"), str(port), MASTER],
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
                page.locator("#activity-list").get_by_text("Reload survived").wait_for(timeout=5000)
                assert page.input_value("#pair-code") == ""

                # Lock both removeItem and setItem so credential cannot be erased.
                page.evaluate(
                    """() => {
                      const proto = Object.getPrototypeOf(window.localStorage);
                      proto.removeItem = () => { throw new Error("blocked"); };
                      proto.setItem = () => { throw new Error("blocked"); };
                    }"""
                )
                page.click("#sign-out-btn")
                banner = page.locator("#status-banner").inner_text()
                assert banner != "Offline"
                assert "still paired" in banner.lower()
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_scr1_phone_pairs_in_memory_when_browser_blocks_site_storage(tmp_path: Path) -> None:
    """018 R1: Blocking localStorage (SecurityError) still allows in-memory pairing."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", _PAIR_SERVER, str(tmp_path / "data"), str(port), MASTER],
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
                page.add_init_script(
                    "Object.defineProperty(window, 'localStorage', {"
                    " get() { throw new DOMException('blocked', 'SecurityError'); }"
                    "});"
                )
                page.goto(f"{base}/")
                page.fill("#pair-code", code1)
                page.click("#pair-btn")
                page.locator("#activity-list").get_by_text("Reload survived").wait_for(timeout=5000)
                assert page.input_value("#pair-code") == ""
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_scr1_sign_out_warns_still_paired_when_storage_read_throws_security_error(
    tmp_path: Path,
) -> None:
    """018 R1: Temporary SecurityError on localStorage getter during Sign Out warns still paired."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", _PAIR_SERVER, str(tmp_path / "data"), str(port), MASTER],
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
                page.locator("#activity-list").get_by_text("Reload survived").wait_for(timeout=5000)
                assert page.input_value("#pair-code") == ""

                # Simulate temporary SecurityError on localStorage access during Sign Out.
                page.evaluate(
                    "() => Object.defineProperty(window, 'localStorage', {"
                    " configurable: true,"
                    " get() { throw new DOMException('blocked', 'SecurityError'); }"
                    "})"
                )
                page.click("#sign-out-btn")
                banner = page.locator("#status-banner").inner_text()
                assert banner != "Offline"
                assert "still paired" in banner.lower()
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)

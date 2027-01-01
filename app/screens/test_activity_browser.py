"""Playwright browser tests for Phone Money & Activity screen (007 T05, R1/R2/R3)."""

import socket
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import Browser, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

ROOT = Path(__file__).resolve().parent.parent.parent
MASTER = "test-master-secret-activity-007-5"

_ACTIVITY_SERVER = """
import sys
from pathlib import Path
from aiohttp import web
from contracts.generated.homie_activity_1 import ActivityEntriesItem
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.activity import ActivityLedger
from harness.runner.job_types import JobConfig

data_dir, port, key = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
data_dir.mkdir(exist_ok=True)
clock_s = 1798718400.0
settings = Settings(
    host="127.0.0.1", port=port, data_dir=data_dir, master_key=key,
    bootstrap_home="home-act", engine=EngineSettings(kind="off", config=JobConfig()),
)
rt = HomieRuntime(settings, store=FakeStore(), clock=FakeClock(clock_s))
ledger = ActivityLedger(rt.records, "home-act")
ledger.record_entry(
    "2026-12-31",
    ActivityEntriesItem(
        entry_id="act-1",
        timestamp=int(clock_s),
        summary="Planned dinner menu",
        receiver="Instamart",
        cost_inr=12.5,
        estimated=False,
        words="secret garlic curry",
    ),
    owner="admin",
)
admin_c1 = rt.front_door.issue_code("home-act", approver=True)
admin_c2 = rt.front_door.issue_code("home-act", approver=True)
member_c1 = rt.front_door.issue_code("home-act", approver=False, member="asha")
print(f"CODES {admin_c1} {admin_c2} {member_c1}", flush=True)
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


def test_scr1_admin_views_activity_edits_limit_tops_up_20_and_switches_languages(
    tmp_path: Path,
) -> None:
    """007 R1/R2/R3: Admin sees activity & cost, edits daily limit, adds ₹20, switches EN/HI/MR."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", _ACTIVITY_SERVER, str(tmp_path / "data"), str(port), MASTER],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None
        parts = proc.stdout.readline().strip().split()
        admin_c1, admin_c2 = parts[1], parts[2]
        time.sleep(0.3)
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.goto(f"{base}/")
                page.fill("#pair-code", admin_c1)
                page.click("#pair-btn")

                page.locator("#activity-list").get_by_text("Planned dinner menu").wait_for(
                    timeout=5000
                )
                assert "Instamart" in page.locator("#activity-list").inner_text()
                summary = page.locator("#activity-summary").inner_text()
                assert "12.50" in summary
                assert "50" in summary
                page.fill("#limit-daily-input", "80")
                page.click("#limit-save-btn")
                page.locator("#activity-summary").get_by_text("80").wait_for(timeout=5000)
                page.click("#limit-topup-btn")
                page.locator("#activity-summary").get_by_text("100").wait_for(timeout=5000)

                # Switch to Hindi and Marathi and verify localized headings & top-up button.
                page.select_option("#lang-select", "hi")
                assert "खर्च" in page.locator("#activity-heading").inner_text()
                assert "₹20" in page.locator("#limit-topup-btn").inner_text()

                page.select_option("#lang-select", "mr")
                assert "खर्च" in page.locator("#activity-heading").inner_text()
                assert "₹20" in page.locator("#limit-topup-btn").inner_text()

                # Reload and re-pair -> persisted ₹100 daily cap survives reload.
                page.reload()
                page.fill("#pair-code", admin_c2)
                page.click("#pair-btn")
                page.locator("#activity-summary").get_by_text("100").wait_for(timeout=5000)
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_scr1_member_sees_activity_without_admin_private_words_and_cannot_edit_limits(
    tmp_path: Path,
) -> None:
    """007 R1/R2: Member reads household activity without private words and is refused on edits."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", _ACTIVITY_SERVER, str(tmp_path / "data"), str(port), MASTER],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None
        member_c1 = proc.stdout.readline().strip().split()[3]
        time.sleep(0.3)
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.goto(f"{base}/")
                page.fill("#pair-code", member_c1)
                page.click("#pair-btn")

                page.locator("#activity-list").get_by_text("Planned dinner menu").wait_for(
                    timeout=5000
                )
                body_text = page.locator("#activity-list").inner_text()
                assert "12.50" in body_text
                assert "secret garlic curry" not in body_text

                page.fill("#limit-daily-input", "200")
                page.click("#limit-save-btn")
                page.locator("#limits-status").get_by_text("Only household admins").wait_for(
                    timeout=5000
                )
                assert "50" in page.locator("#activity-summary").inner_text()
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_scr1_delayed_activity_response_cannot_restore_cleared_screen(tmp_path: Path) -> None:
    """007 R2 / CON-4: A late fetchActivity response after clear() never restores private data."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", _ACTIVITY_SERVER, str(tmp_path / "data"), str(port), MASTER],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None
        admin_c1 = proc.stdout.readline().strip().split()[1]
        time.sleep(0.3)
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.goto(f"{base}/")
                # Defer fetchActivity, call load() then clear(), then resolve with private data.
                leaked = page.evaluate(
                    """async () => {
                        let resolveFetch;
                        const deferred = new Promise((r) => { resolveFetch = r; });
                        const client = { fetchActivity: () => deferred };
                        const panel = window.HomieActivity.createActivityPanel({
                            client, t: (k) => k
                        });
                        const loadPromise = panel.load();
                        panel.clear();
                        resolveFetch({
                            ok: true, status: 200,
                            data: {
                                spent_today_inr: 12.5, daily_limit_inr: 50, topup_today_inr: 0,
                                total_limit_inr: 0, limit_reached: false, revision: 1,
                                entries: [{ summary: "Dinner", cost_inr: 12.5, words: "private-a" }]
                            }
                        });
                        await loadPromise;
                        return document.getElementById("activity-list").innerText;
                    }"""
                )
                assert "private-a" not in leaked
                assert "Dinner" not in leaked
                assert admin_c1
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)

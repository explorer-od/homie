"""Playwright browser tests for Phone Lists screen (018 T03, R3, SCR-1/SCR-2)."""

import socket
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import Browser, Page, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

ROOT = Path(__file__).resolve().parent.parent.parent
MASTER = "test-master-secret-lists-ui-018"
_TWO_ITEMS = 2

_LISTS_SERVER = """
import sys
from pathlib import Path
from aiohttp import web
from harness.app.engine_settings import EngineSettings
from harness.app.owner import switch_on
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.runner.job_types import JobConfig

data_dir, port, key = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
data_dir.mkdir(exist_ok=True)
settings = Settings(
    host="127.0.0.1", port=port, data_dir=data_dir, master_key=key,
    bootstrap_home="home-lists", named_homes=("home-lists", "home-other"),
    engine=EngineSettings(kind="off", config=JobConfig()),
)
rt = HomieRuntime(settings, store=FakeStore(), clock=FakeClock(2000.0))
lists_json = Path("items/skills/lists/item.json").resolve()
switch_on(rt.registry, "home-lists", (lists_json,))
switch_on(rt.registry, "home-other", (lists_json,))
code_a = rt.front_door.issue_code("home-lists", approver=True)
code_b = rt.front_door.issue_code("home-other", approver=True)
print(f"CODE {code_a} {code_b}", flush=True)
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


def _verify_irreversible_edit_and_remove(page: Page) -> None:
    """Declining edit/remove warns Cannot be undone and preserves items; confirming applies."""
    first = page.locator("#lists-items li").first
    first.locator("input[data-role='edit']").fill("2L Milk")
    first.locator("button[data-action='save']").click()
    banner = page.locator("#lists-items li[data-role='confirm-banner']")
    assert "Cannot be undone" in banner.inner_text()
    banner.locator("button[data-action='cancel-mutation']").click()
    assert "2L Milk" not in page.locator("#lists-items").inner_text()
    first = page.locator("#lists-items li").first
    first.locator("input[data-role='edit']").fill("2L Milk")
    first.locator("button[data-action='save']").click()
    page.click("button[data-action='confirm-mutation']")
    page.locator("#lists-items").get_by_text("2L Milk").wait_for(timeout=5000)
    page.reload()
    page.locator("#lists-items").get_by_text("2L Milk").wait_for(timeout=5000)

    page.locator("#lists-items li").nth(1).locator("button[data-action='remove']").click()
    assert (
        "Cannot be undone"
        in page.locator("#lists-items li[data-role='confirm-banner']").inner_text()
    )
    page.click("button[data-action='cancel-mutation']")
    assert page.locator("#lists-items li").count() == _TWO_ITEMS
    page.locator("#lists-items li").nth(1).locator("button[data-action='remove']").click()
    page.click("button[data-action='confirm-mutation']")
    page.wait_for_function("() => document.querySelectorAll('#lists-items li').length === 1")


def test_scr1_phone_lists_add_edit_remove_clear_xss_and_languages(tmp_path: Path) -> None:
    """018 R3: Add, literal XSS text, edit, tick-off remove, two-step clear, and EN/HI/MR."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", _LISTS_SERVER, str(tmp_path / "data"), str(port), MASTER],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None
        code = proc.stdout.readline().strip().split()[1]
        time.sleep(0.3)
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.goto(f"{base}/")
                page.fill("#pair-code", code)
                page.click("#pair-btn")
                page.locator("#lists-items").get_by_text("List is empty").wait_for(timeout=5000)
                page.fill("#list-add-input", "Milk")
                page.click("#list-add-btn")
                page.locator("#lists-items").get_by_text("Milk").wait_for(timeout=5000)
                page.fill("#list-add-input", "<b>Eggs</b>")
                page.click("#list-add-btn")
                page.locator("#lists-items").get_by_text("<b>Eggs</b>").wait_for(timeout=5000)
                assert page.locator("#lists-items b").count() == 0
                _verify_irreversible_edit_and_remove(page)
                page.select_option("#lang-select", "hi")
                assert "सूची" in page.locator("#lists-heading").inner_text()
                page.select_option("#lang-select", "mr")
                assert "यादी" in page.locator("#lists-heading").inner_text()
                page.select_option("#lang-select", "en")
                page.click("#list-clear-btn")
                assert "Cannot be undone" in page.locator("#list-clear-confirm-btn").inner_text()
                page.click("#list-clear-confirm-btn")
                page.locator("#lists-items").get_by_text("List is empty").wait_for(timeout=5000)
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_scr1_delayed_lists_response_cannot_restore_cleared_screen_after_sign_out(
    tmp_path: Path,
) -> None:
    """018 R3: Signing out while GET /lists is in flight never restores private list items."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", _LISTS_SERVER, str(tmp_path / "data"), str(port), MASTER],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None
        _, code, code_b = proc.stdout.readline().strip().split()
        time.sleep(0.3)
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.goto(f"{base}/")
                page.fill("#pair-code", code)
                page.click("#pair-btn")
                page.locator("#lists-items").get_by_text("List is empty").wait_for(timeout=5000)
                page.fill("#list-add-input", "Secret Apples")
                page.click("#list-add-btn")
                page.locator("#lists-items").get_by_text("Secret Apples").wait_for(timeout=5000)
                page.fill("#list-add-input", "Unsent Private Draft")

                # Delay the next GET /lists on reload, then click Sign Out before it resolves.
                page.route(
                    "**/lists",
                    lambda route: (time.sleep(0.4), route.continue_()),
                )
                page.click("#sign-out-btn")
                page.wait_for_timeout(500)
                assert page.input_value("#list-add-input") == ""
                assert "Secret Apples" not in page.locator("#lists-items").inner_text()

                # Pair second household: must see neither Home A's items nor unsent draft.
                page.unroute("**/lists")
                page.fill("#pair-code", code_b)
                page.click("#pair-btn")
                page.locator("#lists-items").get_by_text("List is empty").wait_for(timeout=5000)
                assert page.input_value("#list-add-input") == ""
                assert "Secret Apples" not in page.locator("#lists-items").inner_text()
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)

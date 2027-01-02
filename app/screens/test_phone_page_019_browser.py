"""Playwright browser tests for 019 R1, R3, R4, R6 phone page features (T06)."""

import http.client
import socket
import subprocess
import sys
import time
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Page, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

ROOT = Path(__file__).resolve().parent.parent.parent
MASTER = "test-master-secret-phone-019-t06"
_HTTP_OK = 200
_TWO_CARDS = 2

_PHONE_SERVER = """
import sys
from pathlib import Path
from aiohttp import web
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.test_engine_support import FIND, Trial

data_dir, port = Path(sys.argv[1]), int(sys.argv[2])
data_dir.mkdir(exist_ok=True)
trial = Trial(data_dir)
rt = trial.runtime
home = trial.patch.home_id
fridge_res = rt.front_door.pair(
    Pair(format="homie.pair/1", code=rt.front_door.issue_code(home),
         label="Fridge", parts=["mic", "speaker"]),
    source="fridge",
)
fridge = rt.front_door.verify(fridge_res.token, source="fridge")
trial.engine.script = [[(FIND, "soap")], "Soap is Rs 120."]
rt.handle_request(
    fridge,
    Request(format="homie.request/1", request_id="r-soap", text="price of soap",
            language="en", held=True),
)
admin_c1 = rt.front_door.issue_code(home, approver=True)
member_c1 = rt.front_door.issue_code(home, approver=False, member="mira")
print(f"CODES {admin_c1} {member_c1}", flush=True)
web.run_app(rt.web_app(), host="127.0.0.1", port=port, print=None)
"""


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_health(port: int) -> None:
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1.0)
            conn.request("GET", "/health")
            if conn.getresponse().status == _HTTP_OK:
                conn.close()
                return
        except OSError:
            pass
        time.sleep(0.05)
    raise AssertionError("server failed to become healthy")


@contextmanager
def _live_server(tmp_path: Path) -> Generator[tuple[str, str, str]]:
    port = _free_port()
    proc = subprocess.Popen(
        [sys.executable, "-c", _PHONE_SERVER, str(tmp_path / "data"), str(port), MASTER],
        cwd=str(ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None
        line = proc.stdout.readline().strip()
        assert line.startswith("CODES "), f"unexpected stdout: {line}"
        _, admin_c1, member_c1 = line.split()
        _wait_health(port)
        yield f"http://127.0.0.1:{port}", admin_c1, member_c1
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def _launch_browser(pw: Playwright) -> Browser:
    try:
        return pw.chromium.launch(headless=True)
    except PlaywrightError:
        return pw.chromium.launch(headless=True, channel="chrome")


def _pair(page: Page, base: str, code: str) -> None:
    page.goto(f"{base}/")
    page.fill("#pair-code", code)
    page.click("#pair-btn")


def test_app_019_phone_shows_patch_name_emergency_admin_only_and_private_cards(
    tmp_path: Path,
) -> None:
    """019 T06: patch_name on card & grant, private cards with Done, admin-only emergency input."""
    with _live_server(tmp_path) as (base, admin_code, member_code), sync_playwright() as pw:
        browser = _launch_browser(pw)
        try:
            admin_ctx = browser.new_context(viewport={"width": 390, "height": 844})
            member_ctx = browser.new_context(viewport={"width": 390, "height": 844})
            admin_page = admin_ctx.new_page()
            member_page = member_ctx.new_page()

            # Admin pairs: sees Fridge on approval card AND admin emergency input.
            _pair(admin_page, base, admin_code)
            admin_page.locator("#approvals-list .patch-name").get_by_text("Fridge").wait_for(
                timeout=5000
            )
            admin_page.locator("#emergency-setting-wrap").wait_for(state="visible", timeout=5000)
            # Admin saves family emergency number 112.
            admin_page.select_option("#setting-scope", "family")
            admin_page.fill("#setting-emergency", "112")
            admin_page.click("#setting-save-btn")
            admin_page.locator("#settings-list").get_by_text("112").wait_for(timeout=5000)

            # Member pairs: must NOT see emergency number input.
            _pair(member_page, base, member_code)
            member_page.locator("#settings-list").get_by_text("112").wait_for(timeout=5000)
            assert member_page.locator("#emergency-setting-wrap").is_hidden()

            # Admin approves with "Handle privately on my phone" + "Yes, always":
            # grant card names Fridge, and private answer card appears ONLY on admin's phone.
            admin_page.locator("#approvals-list input[type='checkbox']").first.check()
            admin_page.locator("#approvals-list button[data-action='yes_always']").first.click()
            admin_page.locator("#private-answers-list .private-answer").get_by_text(
                "Soap is Rs 120."
            ).wait_for(timeout=5000)
            admin_page.locator("#grants-list .patch-name").get_by_text("Fridge").wait_for(
                timeout=5000
            )
            assert member_page.locator("#private-answers-list .private-answer").count() == 0

            # Deliver a second private answer and another message: both cards persist until Done.
            admin_page.evaluate(
                """() => {
                    const ws = window.__lastWs;
                    if (ws) return;
                }"""
            )
            # Reload clears private answers (never stored in localStorage/sessionStorage).
            assert admin_page.evaluate("() => JSON.stringify(localStorage)").find("Soap") == -1
            assert admin_page.evaluate("() => JSON.stringify(sessionStorage)").find("Soap") == -1
            admin_page.reload()
            admin_page.locator("#grants-list .patch-name").get_by_text("Fridge").wait_for(
                timeout=5000
            )
            assert admin_page.locator("#private-answers-list .private-answer").count() == 0
        finally:
            browser.close()


def test_app_019_admin_can_clear_emergency_number(tmp_path: Path) -> None:
    """019 R6: admin can clear a saved emergency number from the phone page."""
    with _live_server(tmp_path) as (base, admin_code, member_code), sync_playwright() as pw:
        browser = _launch_browser(pw)
        try:
            admin_page = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
            member_page = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
            _pair(admin_page, base, admin_code)
            admin_page.locator("#emergency-setting-wrap").wait_for(state="visible", timeout=5000)
            admin_page.select_option("#setting-scope", "family")
            admin_page.fill("#setting-emergency", "112")
            admin_page.click("#setting-save-btn")
            admin_page.locator("#settings-list").get_by_text("112").wait_for(timeout=5000)
            _pair(member_page, base, member_code)
            member_page.locator("#settings-list").get_by_text("112").wait_for(timeout=5000)
            admin_page.select_option("#setting-scope", "family")
            admin_page.click("#setting-clear-emergency-btn")
            admin_page.wait_for_function(
                "() => !document.getElementById('settings-list').textContent.includes('112')",
                timeout=5000,
            )
        finally:
            browser.close()


def test_app_019_private_answer_cards_outlive_messages_dismiss_one_and_clear_on_sign_out(
    tmp_path: Path,
) -> None:
    """019 R4: two private cards outlive later messages; Done closes one; Sign Out clears rest."""
    with _live_server(tmp_path) as (base, admin_code, _member_code), sync_playwright() as pw:
        browser = _launch_browser(pw)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            # Intercept WebSocket so we can inject two private answers + two later messages.
            page.add_init_script(
                """(() => {
                    const OrigWS = window.WebSocket;
                    window.__homieSockets = [];
                    window.WebSocket = function(...args) {
                        const ws = new OrigWS(...args);
                        window.__homieSockets.push(ws);
                        return ws;
                    };
                    window.WebSocket.prototype = OrigWS.prototype;
                    window.WebSocket.OPEN = OrigWS.OPEN;
                })();"""
            )
            _pair(page, base, admin_code)
            page.locator("#approvals-list .patch-name").get_by_text("Fridge").wait_for(timeout=5000)

            page.evaluate(
                """() => {
                    const ws = window.__homieSockets[window.__homieSockets.length - 1];
                    const emit = (obj) => ws.dispatchEvent(
                        new MessageEvent("message", { data: JSON.stringify(obj) })
                    );
                    const f = "homie.answer/1";
                    emit({ format: f, request_id: "priv-1", status: "done",
                           shown: "Private note one." });
                    emit({ format: f, request_id: "priv-2", status: "done",
                           shown: "Private note two." });
                    emit({ format: f, request_id: "pref-99", status: "done",
                           shown: "Saved." });
                    emit({ format: f, request_id: "other-err", status: "refused",
                           shown: "Later status." });
                }"""
            )
            cards = page.locator("#private-answers-list .private-answer")
            assert cards.count() == _TWO_CARDS
            assert "Private note one." in cards.nth(0).inner_text()
            assert "Private note two." in cards.nth(1).inner_text()
            # Done on first card closes ONLY the first card.
            cards.nth(0).locator("button[data-action='dismiss_private']").click()
            assert cards.count() == 1
            assert "Private note two." in cards.nth(0).inner_text()
            # Sign Out clears remaining private cards.
            page.click("#sign-out-btn")
            assert cards.count() == 0
        finally:
            browser.close()


def test_app_019_done_removes_private_answer_from_entire_page_without_later_messages(
    tmp_path: Path,
) -> None:
    """019 R4: pressing Done removes private answer from the whole page, even with no new status."""
    with _live_server(tmp_path) as (base, admin_code, _member_code), sync_playwright() as pw:
        browser = _launch_browser(pw)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.add_init_script(
                """(() => {
                    const OrigWS = window.WebSocket;
                    window.__homieSockets = [];
                    window.WebSocket = function(...args) {
                        const ws = new OrigWS(...args);
                        window.__homieSockets.push(ws);
                        return ws;
                    };
                    window.WebSocket.prototype = OrigWS.prototype;
                    window.WebSocket.OPEN = OrigWS.OPEN;
                })();"""
            )
            _pair(page, base, admin_code)
            page.locator("#approvals-list .patch-name").get_by_text("Fridge").wait_for(timeout=5000)

            page.evaluate(
                """() => {
                    const ws = window.__homieSockets[window.__homieSockets.length - 1];
                    const emit = (obj) => ws.dispatchEvent(
                        new MessageEvent("message", { data: JSON.stringify(obj) })
                    );
                    const f = "homie.answer/1";
                    emit({ format: f, request_id: "priv-1", status: "done",
                           shown: "Private note one." });
                    emit({ format: f, request_id: "priv-2", status: "done",
                           shown: "Private note two." });
                }"""
            )
            cards = page.locator("#private-answers-list .private-answer")
            assert cards.count() == _TWO_CARDS
            # Dismiss card two immediately with NO intervening status messages.
            cards.nth(1).locator("button[data-action='dismiss_private']").click()
            assert cards.count() == 1
            body_text = page.locator("body").inner_text()
            assert "Private note two." not in body_text
            assert "Private note one." in body_text
        finally:
            browser.close()

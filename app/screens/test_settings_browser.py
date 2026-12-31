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


_ROLES_SERVER = """
import sys
from pathlib import Path
from aiohttp import web
from contracts.generated.homie_preferences_1 import Preferences, PreferencesBindingsItem
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.ports.clock import FakeClock
from harness.records.preferences import SettingsRecord
from harness.runner.job_types import JobConfig

data_dir, port, key = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
data_dir.mkdir(exist_ok=True)
settings = Settings(
    host="127.0.0.1", port=port, data_dir=data_dir, master_key=key,
    bootstrap_home="home-roles", engine=EngineSettings(kind="off", config=JobConfig()),
)
rt = HomieRuntime(settings, clock=FakeClock(1000.0))
SettingsRecord(rt.records, "home-roles", None).save(
    Preferences(
        format="homie.preferences/1", revision=0, language="en", session_seconds=300,
        bindings=[PreferencesBindingsItem(slot="shopping", reference="list.family")],
    )
)
adm = rt.front_door.issue_code("home-roles", approver=True)
adm2 = rt.front_door.issue_code("home-roles", approver=True)
m1 = rt.front_door.issue_code("home-roles", member="asha")
print(f"CODES {adm} {adm2} {m1}", flush=True)
web.run_app(rt.web_app(), host="127.0.0.1", port=port, print=None)
"""


def _start_roles(tmp_path: Path) -> tuple[subprocess.Popen[str], str, str, str, str]:
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", _ROLES_SERVER, str(tmp_path / "data"), str(port), MASTER],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert proc.stdout is not None
    _, adm, adm2, m1 = proc.stdout.readline().strip().split()
    time.sleep(0.3)
    return proc, base, adm, adm2, m1


def test_scr1_admin_changes_family_from_page(tmp_path: Path) -> None:
    """An admin edits family defaults from visible controls on the phone page."""
    proc, base, adm, _adm2, _m1 = _start_roles(tmp_path)
    try:
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.goto(f"{base}/")
                page.fill("#pair-code", adm)
                page.click("#pair-btn")
                page.locator("#settings-list").get_by_text("list.family").wait_for(timeout=5000)
                page.select_option("#setting-scope", "family")
                page.fill("#setting-slot", "shopping")
                page.fill("#setting-ref", "list.home.new")
                page.click("#setting-save-btn")
                page.locator("#settings-list").get_by_text("list.home.new").wait_for(timeout=5000)
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_scr2_member_cannot_edit_family_from_page(tmp_path: Path) -> None:
    """A member selecting family scope on the phone page is refused and family default stays."""
    proc, base, _adm, _adm2, m1 = _start_roles(tmp_path)
    try:
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.goto(f"{base}/")
                page.fill("#pair-code", m1)
                page.click("#pair-btn")
                page.locator("#settings-list").get_by_text("list.family").wait_for(timeout=5000)
                page.select_option("#setting-scope", "family")
                page.fill("#setting-slot", "shopping")
                page.fill("#setting-ref", "list.hack")
                page.click("#setting-save-btn")
                page.locator("#status-banner").get_by_text("cannot change").wait_for(timeout=5000)
                assert "list.family" in page.locator("#settings-list").inner_text()
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_scr1_member_edits_and_resets_session_and_language(tmp_path: Path) -> None:
    """A member edits personal language and session duration and resets them to family defaults."""
    proc, base, _adm, _adm2, m1 = _start_roles(tmp_path)
    try:
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.goto(f"{base}/")
                page.fill("#pair-code", m1)
                page.click("#pair-btn")
                page.locator("#settings-list").get_by_text("list.family").wait_for(timeout=5000)
                page.select_option("#setting-scope", "personal")
                page.select_option("#setting-lang", "hi")
                page.fill("#setting-session", "600")
                page.click("#setting-save-btn")
                page.locator("#settings-list").get_by_text("600s").wait_for(timeout=5000)
                assert "hi" in page.locator("#settings-list").inner_text()
                page.click("#setting-reset-prefs-btn")
                page.locator("#settings-list").get_by_text("300s").wait_for(timeout=5000)
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_scr1_stale_revision_preserves_draft(tmp_path: Path) -> None:
    """When two phones race on the same revision, the loser sees conflict and keeps their draft."""
    proc, base, adm1, adm2, _m1 = _start_roles(tmp_path)
    try:
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                p1 = browser.new_page(viewport={"width": 390, "height": 844})
                p2 = browser.new_page(viewport={"width": 390, "height": 844})
                for p, code in ((p1, adm1), (p2, adm2)):
                    p.goto(f"{base}/")
                    p.fill("#pair-code", code)
                    p.click("#pair-btn")
                    p.locator("#settings-list").get_by_text("list.family").wait_for(timeout=5000)
                p2.select_option("#setting-scope", "family")
                p2.fill("#setting-slot", "shopping")
                p2.fill("#setting-ref", "cart.second")

                p1.select_option("#setting-scope", "family")
                p1.fill("#setting-slot", "shopping")
                p1.fill("#setting-ref", "cart.first")
                p1.click("#setting-save-btn")
                p1.locator("#settings-list").get_by_text("cart.first").wait_for(timeout=5000)

                p2.click("#setting-save-btn")
                p2.locator("#status-banner").get_by_text("changed elsewhere").wait_for(timeout=5000)
                assert p2.input_value("#setting-ref") == "cart.second"
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_scr2_personal_edits_never_leak_into_family_save(tmp_path: Path) -> None:
    """Saving personal lang/session then editing family destination must not copy them to family."""
    proc, base, adm1, _adm2, m1 = _start_roles(tmp_path)
    try:
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                p1 = browser.new_page(viewport={"width": 390, "height": 844})
                p1.goto(f"{base}/")
                p1.fill("#pair-code", adm1)
                p1.click("#pair-btn")
                p1.locator("#settings-list").get_by_text("list.family").wait_for(timeout=5000)
                p1.select_option("#setting-scope", "personal")
                p1.select_option("#setting-lang", "hi")
                p1.fill("#setting-session", "600")
                p1.click("#setting-save-btn")
                p1.locator("#settings-list").get_by_text("600s").wait_for(timeout=5000)

                p1.select_option("#setting-scope", "family")
                p1.fill("#setting-slot", "shopping")
                p1.fill("#setting-ref", "cart.family")
                p1.click("#setting-save-btn")
                p1.locator("#settings-list").get_by_text("cart.family").wait_for(timeout=5000)

                p2 = browser.new_page(viewport={"width": 390, "height": 844})
                p2.goto(f"{base}/")
                p2.fill("#pair-code", m1)
                p2.click("#pair-btn")
                p2.locator("#settings-list").get_by_text("cart.family").wait_for(timeout=5000)
                m_text = p2.locator("#settings-list").inner_text()
                assert "en" in m_text
                assert "300s" in m_text
                assert "600s" not in m_text
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)

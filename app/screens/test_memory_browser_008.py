"""Playwright browser tests for the phone Memory screen (Spec 008 T06)."""

import http.client
import socket
import subprocess
import sys
import time
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

ROOT = Path(__file__).resolve().parent.parent.parent
MASTER = "test-master-secret-memory-008-t06"
_HTTP_OK = 200

_MEMORY_SERVER = """
import sys
from pathlib import Path
from aiohttp import web
from contracts.generated.homie_pair_1 import Pair
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.app.wiring import EngineLinks
from harness.ports.clock import FakeClock
from harness.ports.engine import FakeEngine
from harness.ports.storage import FakeStore
from harness.runner.job_types import JobConfig

data_dir, port, key, kind = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]
data_dir.mkdir(exist_ok=True)
settings = Settings(
    host="127.0.0.1", port=port, data_dir=data_dir, master_key=key,
    bootstrap_home="home-mem",
    engine=EngineSettings(kind=kind, model="m", config=JobConfig()),
)
links = EngineLinks(engine=FakeEngine()) if kind != "off" else None
rt = HomieRuntime(settings, store=FakeStore(), clock=FakeClock(1798718400.0), links=links)
if kind != "off":
    rt.records.put_kv("_system", "trial", "home", "1")
patch_code = rt.front_door.issue_code("home-mem")
kitchen = rt.front_door.pair(
    Pair(format="homie.pair/1", code=patch_code, label="kitchen", parts=["mic", "speaker"]),
    source="patch",
)
admin_c = rt.front_door.issue_code("home-mem", approver=True)
ravi_c = rt.front_door.issue_code("home-mem", approver=False, member="ravi")
seed_c = rt.front_door.issue_code("home-mem", approver=True)
seed = rt.front_door.pair(
    Pair(format="homie.pair/1", code=seed_c, label="seed", parts=["screen"]), source="seed"
)
caller = rt.front_door.verify(seed.token, source="seed")
rt.memory_api.handle(caller, "suggest", {
    "text": "<b>Allergic to peanuts</b>",
    "owner_scope": "shared",
    "owners": ["admin"],
    "source_patch_id": kitchen.patch_id,
    "from_outside": True,
})
rt.memory_api.handle(caller, "suggest", {
    "text": "Do not keep this",
    "owner_scope": "shared",
    "owners": ["admin"],
    "source_patch_id": kitchen.patch_id,
    "from_outside": False,
})
print(f"READY {admin_c} {ravi_c} {kitchen.patch_id}", flush=True)
web.run_app(rt.web_app(), host="127.0.0.1", port=port, print=None)
"""


def _launch_browser(pw: Playwright) -> Browser:
    try:
        return pw.chromium.launch()
    except PlaywrightError:
        return pw.chromium.launch(channel="chrome")


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_ready(port: int) -> None:
    deadline = time.monotonic() + 10.0
    while time.monotonic() < deadline:
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=0.5)
            conn.request("GET", "/health")
            if conn.getresponse().status == _HTTP_OK:
                conn.close()
                return
            conn.close()
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("server did not become healthy")


@contextmanager
def _running_home(tmp_path: Path, kind: str = "gemini") -> Generator[tuple[str, str, str, str]]:
    port = _free_port()
    cmd = [sys.executable, "-c", _MEMORY_SERVER, str(tmp_path / "data"), str(port), MASTER, kind]
    proc = subprocess.Popen(
        cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    try:
        assert proc.stdout is not None
        _, admin_c, ravi_c, patch_id = proc.stdout.readline().strip().split()
        _wait_ready(port)
        yield f"http://127.0.0.1:{port}", admin_c, ravi_c, patch_id
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_scr_008_admin_approves_declines_deletes_and_manages_memory_in_browser(
    tmp_path: Path,
) -> None:
    """008 R1/R3/R5/R7/R9: approve exact words, decline, retention, export, delete, sign-out."""
    with _running_home(tmp_path) as (url, admin_c, _ravi_c, patch_id), sync_playwright() as pw:
        browser = _launch_browser(pw)
        page = browser.new_page()
        page.goto(url)
        page.fill("#pair-code", admin_c)
        page.click("#pair-btn")
        page.wait_for_selector("#memory-section:not([hidden])")
        page.wait_for_selector("#memory-pending-list article")

        # Exact words rendered as plain text (no HTML injection) with outside-text notice.
        pending_text = page.inner_text("#memory-pending-list")
        assert "<b>Allergic to peanuts</b>" in pending_text
        assert page.locator("#memory-pending-list b").count() == 0

        # Approve first suggestion, decline second suggestion.
        page.locator("#memory-pending-list article").first.locator(
            "button[data-action='approve']"
        ).click()
        page.wait_for_selector("#memory-facts-list li")
        assert "<b>Allergic to peanuts</b>" in page.inner_text("#memory-facts-list")
        page.locator("#memory-pending-list article").first.locator(
            "button[data-action='decline']"
        ).click()
        page.wait_for_function(
            "() => document.querySelectorAll('#memory-pending-list article').length === 0"
        )
        assert "Do not keep this" not in page.inner_text("#memory-facts-list")

        # Change retention to 1d and verify recipient + duration are shown before clicking Allow.
        page.select_option(f"#memory-retention-list select[data-patch-id='{patch_id}']", "1d")
        page.click(f"#memory-retention-list button[data-patch-id='{patch_id}']")
        page.wait_for_selector("#memory-share-shared-controls:not([hidden])")
        summary_before = page.inner_text("#memory-share-summary")
        assert "gemini" in summary_before
        assert "until you revoke it" in summary_before
        assert page.locator("#memory-grant-shared-facts-btn").is_enabled()
        page.click("#memory-grant-shared-facts-btn")
        page.wait_for_selector("#memory-share-list li")
        assert "gemini" in page.inner_text("#memory-share-list")
        page.locator("#memory-share-list button[data-action='revoke']").first.click()
        page.wait_for_function(
            "() => document.querySelectorAll('#memory-share-list li').length === 0"
        )

        # Delete the saved fact and verify sign-out clears the Memory panel.
        page.locator("#memory-facts-list button[data-action='delete']").first.click()
        page.wait_for_function(
            "() => document.querySelectorAll('#memory-facts-list li').length === 0"
        )
        page.click("#sign-out-btn")
        page.wait_for_selector("#memory-section", state="hidden")
        browser.close()


def test_scr_008_member_sees_only_owned_facts_and_personal_export_controls(
    tmp_path: Path,
) -> None:
    """008 R4/R5/R9: member phone hides unowned facts and hides shared export controls."""
    with _running_home(tmp_path) as (url, admin_c, ravi_c, _patch_id), sync_playwright() as pw:
        browser = _launch_browser(pw)
        admin_page = browser.new_page()
        admin_page.goto(url)
        admin_page.fill("#pair-code", admin_c)
        admin_page.click("#pair-btn")
        admin_page.wait_for_selector("#memory-pending-list article")
        admin_page.locator("#memory-pending-list article").first.locator(
            "button[data-action='approve']"
        ).click()
        admin_page.wait_for_selector("#memory-facts-list li")

        ravi_page = browser.new_page()
        ravi_page.goto(url)
        ravi_page.fill("#pair-code", ravi_c)
        ravi_page.click("#pair-btn")
        ravi_page.wait_for_selector("#memory-section:not([hidden])")
        assert "Allergic to peanuts" not in ravi_page.inner_text("#memory-section")
        assert ravi_page.locator("#memory-share-shared-controls").is_hidden()
        ravi_summary = ravi_page.inner_text("#memory-share-summary")
        assert "gemini" in ravi_summary
        assert "until you revoke it" in ravi_summary
        ravi_page.click("#memory-grant-personal-facts-btn")
        ravi_page.wait_for_selector("#memory-share-list li")
        browser.close()


def test_scr_008_unknown_provider_disables_sharing_buttons_in_browser(tmp_path: Path) -> None:
    """008 R9: when no online provider is configured, sharing buttons stay disabled."""
    with (
        _running_home(tmp_path, kind="off") as (url, admin_c, _ravi_c, _patch_id),
        sync_playwright() as pw,
    ):
        browser = _launch_browser(pw)
        page = browser.new_page()
        page.goto(url)
        page.fill("#pair-code", admin_c)
        page.click("#pair-btn")
        page.wait_for_selector("#memory-section:not([hidden])")
        assert "disabled" in page.inner_text("#memory-share-summary").lower()
        assert page.locator("#memory-grant-shared-facts-btn").is_disabled()
        assert page.locator("#memory-grant-personal-facts-btn").is_disabled()
        browser.close()

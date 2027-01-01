"""Playwright browser tests for admin Family & Patches screen (018 R4)."""

import http.client
import json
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
MASTER = "test-master-secret-members-018-4"
_HTTP_OK = 200

_MEMBERS_SERVER = """
import sys
from pathlib import Path
from aiohttp import web
from contracts.generated.homie_pair_1 import Pair
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.runner.job_types import JobConfig

data_dir, port, key = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
data_dir.mkdir(exist_ok=True)
settings = Settings(
    host="127.0.0.1", port=port, data_dir=data_dir, master_key=key,
    bootstrap_home="home-ui", engine=EngineSettings(kind="off", config=JobConfig()),
)
rt = HomieRuntime(settings, store=FakeStore(), clock=FakeClock(1798718400.0))
patch_code = rt.front_door.issue_code("home-ui")
nightstand = rt.front_door.pair(
    Pair(format="homie.pair/1", code=patch_code, label="nightstand", parts=["mic", "speaker"]),
    source="patch",
)
shared_code = rt.front_door.issue_code("home-ui")
rt.front_door.pair(
    Pair(format="homie.pair/1", code=shared_code, label="kitchen", parts=["mic", "speaker"]),
    source="patch-2",
)
sam_code = rt.front_door.issue_code("home-ui", approver=False, member="sam")
sam_phone = rt.front_door.pair(
    Pair(format="homie.pair/1", code=sam_code, label="sam-phone", parts=["screen"]),
    source="sam",
)
rt.front_door.set_ownership("home-ui", nightstand.patch_id, ["sam"], personal=True)
if len(sys.argv) > 4 and sys.argv[4] == "drop-sam":
    rt.front_door.remove("home-ui", sam_phone.patch_id)
admin_c1 = rt.front_door.issue_code("home-ui", approver=True)
admin_c2 = rt.front_door.issue_code("home-ui", approver=True)
member_c1 = rt.front_door.issue_code("home-ui", approver=False, member="mira")
print(f"CODES {admin_c1} {admin_c2} {member_c1}", flush=True)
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
def _running_home(tmp_path: Path, extra_arg: str = "") -> Generator[tuple[str, int, str, str, str]]:
    port = _free_port()
    cmd = [sys.executable, "-c", _MEMBERS_SERVER, str(tmp_path / "data"), str(port), MASTER]
    if extra_arg:
        cmd.append(extra_arg)
    proc = subprocess.Popen(
        cmd,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None
        line = proc.stdout.readline().strip()
        _, admin_c1, admin_c2, member_c1 = line.split()
        url = f"http://127.0.0.1:{port}"
        _wait_ready(port)
        yield url, port, admin_c1, admin_c2, member_c1
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_scr_018_admin_creates_member_and_assigns_personal_patch_in_browser(
    tmp_path: Path,
) -> None:
    """018 R4: Admin issues member code, assigns personal patch, switches HI/MR, and clears."""
    with _running_home(tmp_path) as (url, port, admin_c1, _a2, _m1), sync_playwright() as pw:
        browser = _launch_browser(pw)
        page = browser.new_page()
        page.goto(url)
        page.fill("#pair-code", admin_c1)
        page.click("#pair-btn")
        page.wait_for_selector("#members-section:not([hidden])")
        assert "nightstand" in page.inner_text("#patches-list")

        page.fill("#member-name-input", "asha")
        page.click("#member-code-btn")
        page.wait_for_function(
            "() => (document.getElementById('member-code-output')?.textContent || '')"
            ".includes('PAIR-')"
        )
        issued = page.inner_text("#member-code-output").split("PAIR-")[1].strip()
        pair_body = json.dumps(
            {
                "format": "homie.pair/1",
                "code": f"PAIR-{issued}",
                "label": "asha-phone",
                "parts": ["screen"],
            }
        )
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("POST", "/pair", body=pair_body, headers={"Content-Type": "application/json"})
        assert conn.getresponse().status == _HTTP_OK
        conn.close()

        page.reload()
        page.wait_for_selector("#members-section:not([hidden])")
        assert "asha" in page.inner_text("#members-list")

        night = page.locator("#patches-list article:has-text('nightstand')")
        night.locator("select").select_option("asha")
        night.locator("button:has-text('Assign personal')").click()
        page.wait_for_function(
            "() => (document.getElementById('patches-list')?.textContent || '')"
            ".includes('Personal: asha')"
        )
        page.select_option("#lang-select", "hi")
        assert "परिवार और पैच" in page.inner_text("#members-heading")
        page.select_option("#lang-select", "mr")
        assert "कुटुंब आणि पॅचेस" in page.inner_text("#members-heading")
        page.select_option("#lang-select", "en")
        night.locator("button:has-text('Make shared')").click()
        page.wait_for_function(
            "() => !((document.getElementById('patches-list')?.textContent || '')"
            ".includes('Personal: asha'))"
        )
        browser.close()


def test_scr_018_unassigned_personal_patch_is_not_shown_as_shared(tmp_path: Path) -> None:
    """018 R4: Removing a personal owner's last phone shows Unassigned personal, not Shared."""
    with (
        _running_home(tmp_path, "drop-sam") as (url, _p, admin_c1, _a2, _m1),
        sync_playwright() as pw,
    ):
        browser = _launch_browser(pw)
        page = browser.new_page()
        page.goto(url)
        page.fill("#pair-code", admin_c1)
        page.click("#pair-btn")
        page.wait_for_selector("#members-section:not([hidden])")
        night = page.locator("#patches-list article:has-text('nightstand')")
        kitchen = page.locator("#patches-list article:has-text('kitchen')")
        assert "Unassigned personal patch" in night.inner_text()
        assert "Shared" not in night.locator("p").inner_text()
        assert "Shared" in kitchen.locator("p").inner_text()
        page.reload()
        page.wait_for_selector("#members-section:not([hidden])")
        assert "Unassigned personal patch" in night.inner_text()
        page.select_option("#lang-select", "hi")
        assert "बिना मालिक का निजी पैच" in night.inner_text()
        page.select_option("#lang-select", "mr")
        assert "मालक नसलेला वैयक्तिक पॅच" in night.inner_text()
        page.select_option("#lang-select", "en")
        night.locator("button:has-text('Make shared')").click()
        page.wait_for_function(
            "() => !((document.getElementById('patches-list')?.textContent || '')"
            ".includes('Unassigned personal patch'))"
        )
        assert "Shared" in night.locator("p").inner_text()
        browser.close()


def test_scr_018_non_admin_hides_members_and_sign_out_clears_state(tmp_path: Path) -> None:
    """018 R4: Non-admin hides admin section; Sign Out clears private members/patches UI."""
    with _running_home(tmp_path) as (url, _port, _a1, admin_c2, member_c1), sync_playwright() as pw:
        browser = _launch_browser(pw)
        page = browser.new_page()
        page.goto(url)
        page.fill("#pair-code", member_c1)
        page.click("#pair-btn")
        page.wait_for_function("() => document.getElementById('pair-code').value === ''")
        assert page.is_hidden("#members-section")

        page.click("#sign-out-btn")
        page.fill("#pair-code", admin_c2)
        page.click("#pair-btn")
        page.wait_for_selector("#members-section:not([hidden])")
        page.click("#sign-out-btn")
        assert page.is_hidden("#members-section")
        assert page.inner_text("#members-list").strip() == ""
        assert page.inner_text("#patches-list").strip() == ""
        browser.close()

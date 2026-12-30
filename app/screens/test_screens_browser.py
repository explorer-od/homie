"""Real-browser (Playwright) tests for shipped phone screens in EN/HI/MR (006 T09, PHN-1, SCR-3)."""

import http.client
import json
import socket
import subprocess
import sys
import time
from http import HTTPStatus
from pathlib import Path

from playwright.sync_api import Browser, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from app.screens.test_screens import run_screens_js

ROOT = Path(__file__).resolve().parent.parent.parent
MIN_BODY_PX = 18.0
MIN_TAP_PX = 44.0
START_TIMEOUT_S = 10.0
MASTER = "test-master-secret-screens-006-1"


def _launch_browser(pw: Playwright) -> Browser:
    """Launch Playwright Chromium (Docker/local) or system Chrome fallback (CI/host)."""
    try:
        return pw.chromium.launch()
    except PlaywrightError:
        return pw.chromium.launch(channel="chrome")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_health(port: int) -> None:
    deadline = time.monotonic() + START_TIMEOUT_S
    while time.monotonic() < deadline:
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1.0)
            conn.request("GET", "/health")
            if conn.getresponse().status == HTTPStatus.OK:
                conn.close()
                return
            conn.close()
        except OSError:
            time.sleep(0.05)
    raise TimeoutError("CLI server did not become healthy")


def test_phn1_stop_reaches_the_client() -> None:
    """Pressing Stop calls client.stopGrant once and removes the grant only on done."""
    result = run_screens_js(
        """
        onEventCb({ kind: "state", state: "online" });
        onEventCb({
          kind: "grant",
          grant: {
            grant_id: "g-live-9",
            ability_id: "demo.shop.find",
            receiver: "demo shop",
            granted_by: "admin",
            ends_at: 0,
            stopped: false,
          },
        });
        const beforeStop = ids["grants-list"].allText();
        const stopBtn = ids["grants-list"].findAll((e) => e.tagName === "BUTTON")[0];
        if (stopBtn) stopBtn.click();
        const whileWaiting = ids["grants-list"].allText();
        onEventCb({
          kind: "answer",
          answer: { request_id: "g-live-9", status: "done", shown: "Stopped." },
        });
        const afterDone = ids["grants-list"].allText();
        console.log(JSON.stringify({
          beforeHasShop: beforeStop.includes("demo shop"),
          whileWaitingHasShop: whileWaiting.includes("demo shop"),
          afterHasShop: afterDone.includes("demo shop"),
          stoppedGrants: calls.stopGrant,
        }));
        """
    )
    assert result["beforeHasShop"] is True
    assert result["whileWaitingHasShop"] is True
    assert result["afterHasShop"] is False
    assert result["stoppedGrants"] == ["g-live-9"]


def test_phn1_refused_stop_keeps_the_permission_shown() -> None:
    """A refused Stop keeps the active permission visible and shows the refusal message."""
    result = run_screens_js(
        """
        onEventCb({ kind: "state", state: "online" });
        onEventCb({
          kind: "grant",
          grant: {
            grant_id: "g-ref-1",
            ability_id: "demo.shop.find",
            receiver: "demo shop",
            granted_by: "admin",
            ends_at: 0,
            stopped: false,
          },
        });
        const stopBtn = ids["grants-list"].findAll((e) => e.tagName === "BUTTON")[0];
        if (stopBtn) stopBtn.click();
        onEventCb({
          kind: "answer",
          answer: {
            request_id: "g-ref-1",
            status: "refused",
            shown: "Only an approving phone can stop this permission.",
          },
        });
        console.log(JSON.stringify({
          grantsText: ids["grants-list"].allText(),
          banner: ids["status-banner"].textContent,
        }));
        """
    )
    assert "demo shop" in str(result["grantsText"])
    assert "No active wider permissions." not in str(result["grantsText"])
    assert "Only an approving phone" in str(result["banner"])


def test_scr1_permission_shows_who_and_until_when() -> None:
    """Active permission cards display who granted it, when it ends, and what was allowed."""
    result = run_screens_js(
        """
        onEventCb({ kind: "state", state: "online" });
        onEventCb({
          kind: "grant",
          grant: {
            grant_id: "g-meta-1",
            ability_id: "demo.shop.find",
            receiver: "demo shop",
            granted_by: "Priya (admin)",
            ends_at: 0,
            stopped: false,
          },
        });
        onEventCb({
          kind: "grant",
          grant: {
            grant_id: "g-meta-2",
            ability_id: "demo.shop.price",
            receiver: "demo shop",
            granted_by: "Asha",
            ends_at: 1893456000,
            stopped: false,
          },
        });
        console.log(JSON.stringify({ text: ids["grants-list"].allText() }));
        """
    )
    text = str(result["text"])
    assert "Priya (admin)" in text
    assert "Until stopped" in text
    assert "Asha" in text
    assert "demo shop: find" in text
    assert "Ends:" in text


def test_scr1_failed_switch_shows_no_old_cards() -> None:
    """After a failed switch attempt, late events from the prior phone never repopulate cards."""
    result = run_screens_js(
        """
        let nextPairOk = true;
        const origCreate = window.HomieClient.createHomieClient;
        let disconnected = 0;
        window.HomieClient.createHomieClient = ({ onEvent }) => {
          const base = origCreate({ onEvent });
          return {
            ...base,
            pair: async (code) => { calls.pair.push(code); return nextPairOk; },
            disconnect: () => { disconnected += 1; },
          };
        };
        if (domReady) domReady();
        onEventCb({ kind: "state", state: "online" });
        onEventCb({
          kind: "approval",
          approval: { approval_id: "ask-a", title: "Old Shop", details: "milk", offers: ["once"] },
        });
        nextPairOk = false;
        ids["pair-code"].value = "bad-code";
        ids["pair-btn"].click();
        await new Promise((r) => setTimeout(r, 10));
        onEventCb({
          kind: "approval",
          approval: { approval_id: "ask-2", title: "Late Shop", details: "x", offers: ["once"] },
        });
        console.log(JSON.stringify({
          disconnected,
          approvals: ids["approvals-list"].allText(),
          banner: ids["status-banner"].textContent,
        }));
        """
    )
    assert result["disconnected"] == 1
    assert "Late Shop" not in str(result["approvals"])
    assert "Offline" in str(result["banner"])


def test_scr1_offline_pair_rejection() -> None:
    """A rejected pair fetch is caught cleanly and shows the localized offline banner."""
    result = run_screens_js(
        """
        const origCreate = window.HomieClient.createHomieClient;
        window.HomieClient.createHomieClient = ({ onEvent }) => {
          const base = origCreate({ onEvent });
          return {
            ...base,
            pair: async () => { throw new Error("network down"); },
            disconnect: () => {},
          };
        };
        if (domReady) domReady();
        ids["pair-code"].value = "123-456";
        ids["pair-btn"].click();
        await new Promise((r) => setTimeout(r, 10));
        console.log(JSON.stringify({ banner: ids["status-banner"].textContent }));
        """
    )
    assert "Offline" in str(result["banner"])


def test_scr2_translated_grant_region() -> None:
    """Grant region uses aria-labelledby on the translated heading instead of fixed English."""
    html = (Path(__file__).with_name("index.html")).read_text(encoding="utf-8")
    assert 'aria-labelledby="grants-heading"' in html
    assert 'aria-label="Active wider permissions"' not in html


def test_phn1_delayed_until_matches_preview() -> None:
    """Waiting 10 minutes after selecting 1 hour still sends the exact previewed deadline."""
    result = run_screens_js(
        """
        let fakeNow = 1700000000000;
        Date.now = () => fakeNow;
        if (domReady) domReady();
        onEventCb({ kind: "state", state: "online" });
        onEventCb({
          kind: "approval",
          approval: {
            approval_id: "ask-delay",
            title: "Check price",
            details: "shampoo",
            offers: ["once", "until"],
          },
        });
        const sel = ids["approvals-list"].findAll((n) => n.tagName === "SELECT")[0];
        sel.change("3600");
        fakeNow += 600 * 1000;
        const btn = ids["approvals-list"].findAll((n) => n.attrs["data-action"] === "yes_until")[0];
        btn.click();
        console.log(JSON.stringify({
          count: calls.approve.length,
          until: calls.approve[0]?.opts?.until ?? 0,
        }));
        """
    )
    assert result["count"] == 1
    assert result["until"] == 1700000000 + 3600


def test_phn1_expired_preview_requires_reselection() -> None:
    """After the previewed deadline passes, Yes-until refuses to send until reselected."""
    result = run_screens_js(
        """
        let fakeNow = 1700000000000;
        Date.now = () => fakeNow;
        if (domReady) domReady();
        onEventCb({ kind: "state", state: "online" });
        onEventCb({
          kind: "approval",
          approval: {
            approval_id: "ask-exp",
            title: "Check price",
            details: "soap",
            offers: ["once", "until"],
          },
        });
        const sel = ids["approvals-list"].findAll((n) => n.tagName === "SELECT")[0];
        sel.change("3600");
        fakeNow += 3601 * 1000;
        const btn = ids["approvals-list"].findAll((n) => n.attrs["data-action"] === "yes_until")[0];
        btn.click();
        const afterExpired = calls.approve.length;
        const expiredText = ids["approvals-list"].allText();
        sel.change("900");
        btn.click();
        console.log(JSON.stringify({
          afterExpired,
          expiredText,
          count: calls.approve.length,
          until: calls.approve[0]?.opts?.until ?? 0,
        }));
        """
    )
    assert result["afterExpired"] == 0
    assert "expired" in str(result["expiredText"]).lower()
    assert result["count"] == 1
    assert result["until"] == 1700003601 + 900


def _start_cli(tmp_path: Path, port: int) -> subprocess.Popen[str]:
    key_file = tmp_path / "homie.key"
    key_file.write_text(MASTER, encoding="utf-8")
    key_file.chmod(0o600)
    env = {
        "PATH": "",
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(tmp_path / "data"),
        "HOMIE_MASTER_KEY_FILE": str(key_file),
        "HOMIE_BOOTSTRAP_HOME": "home-scr",
        "HOMIE_ENGINE": "off",
    }
    return subprocess.Popen(
        [sys.executable, "-m", "harness.app", "--issue-code", "home-scr"],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def test_scr3_hindi_and_marathi_at_large_text_in_a_browser(tmp_path: Path) -> None:
    """Shipped CLI serves full phone screens; HI & MR render at large text without overflow."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = _start_cli(tmp_path, port)
    try:
        _wait_health(port)
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                failed_assets: list[str] = []
                page.on(
                    "response",
                    lambda r: (
                        failed_assets.append(f"{r.status}:{r.url}")
                        if r.status >= HTTPStatus.BAD_REQUEST
                        else None
                    ),
                )
                resp = page.goto(f"{base}/")
                assert resp is not None
                assert resp.status == HTTPStatus.OK
                assert failed_assets == []
                for lang, expected_btn in (("hi", "जोड़ें"), ("mr", "जोडा")):
                    page.select_option("#lang-select", lang, timeout=5000)
                    metrics = page.evaluate(
                        """() => {
                        const bodySize = parseFloat(getComputedStyle(document.body).fontSize);
                        const btn = document.getElementById("pair-btn");
                        const rect = btn ? btn.getBoundingClientRect() : { height: 0 };
                        return {
                          btnText: btn ? btn.textContent : "",
                          bodySize,
                          btnHeight: rect.height,
                          overflow: document.documentElement.scrollWidth
                            > document.documentElement.clientWidth,
                        };
                      }"""
                    )
                    assert metrics["btnText"] == expected_btn
                    assert float(json.dumps(metrics["bodySize"])) >= MIN_BODY_PX
                    assert float(json.dumps(metrics["btnHeight"])) >= MIN_TAP_PX
                    assert metrics["overflow"] is False
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)

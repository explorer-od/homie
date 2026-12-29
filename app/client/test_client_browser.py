"""Real-browser (Playwright) and reconnect tests for app/client/client.js (006 T08, CLI-1/2)."""

import asyncio
import json
import socket
import threading
import time
from http import HTTPStatus
from pathlib import Path
from typing import cast

from aiohttp import web
from playwright.sync_api import Browser, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from app.client.test_client import run_client_js

CLIENT_JS = Path(__file__).with_name("client.js")
SAMPLE_AUTH = "-".join(("tok", "browser", "0001"))
MIN_RECEIVED = 3
SAMPLE_APPROVAL = {
    "format": "homie.approval/1",
    "approval_id": "ask-br-1",
    "job_id": "job-1",
    "title": "Shop: price",
    "receiver": "demo shop",
    "details": "shampoo",
    "undoable": False,
    "expires_at": 2000,
    "offers": ["once", "always"],
}
SAMPLE_GRANT = {
    "format": "homie.grant/1",
    "grant_id": "g-br-1",
    "patch_id": "p-1",
    "item_id": "demo.shop",
    "item_digest": "d1",
    "target_digest": "t1",
    "ability_id": "demo.shop.find",
    "granted_by": "admin",
    "granted_at": 1000,
    "receiver": "demo shop",
    "ends_at": 0,
    "stopped": False,
}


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


def _build_mock_app(received: list[dict[str, object]]) -> web.Application:
    async def index(_req: web.Request) -> web.Response:
        html = (
            "<!doctype html><html><head><meta charset='utf-8'></head>"
            "<body><script src='/client.js'></script></body></html>"
        )
        return web.Response(text=html, content_type="text/html")

    async def client_js(_req: web.Request) -> web.Response:
        return web.Response(
            text=CLIENT_JS.read_text(encoding="utf-8"), content_type="text/javascript"
        )

    async def pair(_req: web.Request) -> web.Response:
        return web.json_response({"patch_id": "phone-1", "token": SAMPLE_AUTH})

    async def ws_handler(req: web.Request) -> web.WebSocketResponse:
        ws = web.WebSocketResponse(protocols=("homie.v1",))
        await ws.prepare(req)
        async for msg in ws:
            data = cast("dict[str, object]", json.loads(str(msg.data)))
            received.append(data)
            if data.get("format") == "homie.hello/1":
                await ws.send_json(SAMPLE_APPROVAL)
                await ws.send_json(SAMPLE_GRANT)
        return ws

    app = web.Application()
    app.router.add_get("/", index)
    app.router.add_get("/client.js", client_js)
    app.router.add_post("/pair", pair)
    app.router.add_get("/ws", ws_handler)
    return app


def _start_mock_phone_server(
    received: list[dict[str, object]],
) -> tuple[str, threading.Event, threading.Thread]:
    port = _free_port()
    ready, stop = threading.Event(), threading.Event()

    def run_loop() -> None:
        async def serve() -> None:
            runner = web.AppRunner(_build_mock_app(received))
            await runner.setup()
            await web.TCPSite(runner, "127.0.0.1", port).start()
            ready.set()
            await asyncio.to_thread(stop.wait)
            await runner.cleanup()

        asyncio.run(serve())

    thread = threading.Thread(target=run_loop, daemon=True)
    thread.start()
    assert ready.wait(timeout=5.0)
    return f"http://127.0.0.1:{port}", stop, thread


def test_cli1_page_in_a_real_browser_pairs_and_answers() -> None:
    """Real Playwright browser at phone size pairs, answers once, and stops a grant."""
    received: list[dict[str, object]] = []
    base_url, stop, thread = _start_mock_phone_server(received)
    try:
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                resp = page.goto(base_url)
                assert resp is not None
                assert resp.status == HTTPStatus.OK
                outcome = page.evaluate(
                    """async () => {
                    const events = [];
                    let gotApproval = null;
                    let gotGrant = null;
                    const client = window.HomieClient.createHomieClient({
                      onEvent: (e) => {
                        events.push(e);
                        if (e.kind === "approval") gotApproval = e.approval;
                        if (e.kind === "grant") gotGrant = e.grant;
                      },
                    });
                    const paired = await client.pair("111-111", "Phone");
                    client.connect();
                    for (let i = 0; i < 40 && (!gotApproval || !gotGrant); i++) {
                      await new Promise((r) => setTimeout(r, 50));
                    }
                    const first = gotApproval
                      ? client.approve(gotApproval, { decision: "yes" })
                      : false;
                    const second = gotApproval
                      ? client.approve(gotApproval, { decision: "yes" })
                      : false;
                    const stopped = gotGrant && typeof client.stopGrant === "function"
                      ? client.stopGrant(gotGrant.grant_id)
                      : false;
                    await new Promise((r) => setTimeout(r, 100));
                    return { paired, first, second, stopped };
                  }"""
                )
                assert outcome == {"paired": True, "first": True, "second": False, "stopped": True}
            finally:
                browser.close()
    finally:
        stop.set()
        thread.join(timeout=5.0)

    deadline = time.monotonic() + 2.0
    while len(received) < MIN_RECEIVED and time.monotonic() < deadline:
        time.sleep(0.05)
    approvals = [m for m in received if m.get("format") == "homie.approval/1"]
    grants = [m for m in received if m.get("format") == "homie.grant/1"]
    assert len(approvals) == 1
    assert approvals[0]["decision"] == "yes"
    assert len(grants) == 1
    assert grants[0]["stopped"] is True


def test_cli2_reconnect_after_the_server_restarts() -> None:
    """Client automatically reconnects after unexpected close without retrying approvals."""
    result = run_client_js(
        """
        const events = [];
        const client = window.HomieClient.createHomieClient({
          baseUrl: "http://127.0.0.1:8080",
          reconnectDelayMs: 10,
          onEvent: (e) => events.push(e),
        });
        const ask = { approval_id: "ask-rc-1", job_id: "j1", title: "Shop" };
        await client.pair("111-111", "Phone");
        client.connect();
        sockets[0]._emit("open");
        const sentOnce = client.approve(ask, { decision: "yes" });
        // Simulate server restart dropping socket 0 unexpectedly.
        sockets[0]._emit("close");
        await new Promise((r) => setTimeout(r, 40));
        const reconnectedCount = sockets.length;
        if (sockets[1]) sockets[1]._emit("open");
        const stateAfterRestart = client.getState();
        const approvalsAfterRestart = sockets[1]
          ? sockets[1].sent.filter((m) => m.format === "homie.approval/1").length
          : -1;
        console.log(JSON.stringify({
          sentOnce,
          reconnectedCount,
          stateAfterRestart,
          approvalsAfterRestart,
        }));
        """
    )
    assert result == {
        "sentOnce": True,
        "reconnectedCount": 2,
        "stateAfterRestart": "online",
        "approvalsAfterRestart": 0,
    }


def test_cli2_revoked_phone_stops_retrying() -> None:
    """A removed phone stops retrying on policy-violation close or repeated handshake failures."""
    result = run_client_js(
        """
        const events = [];
        const client = window.HomieClient.createHomieClient({
          baseUrl: "http://127.0.0.1:8080",
          reconnectDelayMs: 5,
          maxReconnectFailures: 2,
          onEvent: (e) => events.push(e),
        });
        await client.pair("111-111", "Phone");
        client.connect();
        sockets[0]._emit("open");
        // Policy violation (1008) from server on revocation stops retries immediately.
        sockets[0]._emit("close", { code: 1008 });
        await new Promise((r) => setTimeout(r, 30));
        const afterPolicyClose = sockets.length;

        // Re-pair and simulate repeated 401 handshake rejections (never opens).
        await client.pair("222-222", "Phone");
        client.connect();
        const startCount = sockets.length;
        sockets[sockets.length - 1]._emit("close", { code: 1006 });
        await new Promise((r) => setTimeout(r, 25));
        if (sockets.length > startCount) {
          sockets[sockets.length - 1]._emit("close", { code: 1006 });
        }
        await new Promise((r) => setTimeout(r, 60));
        const handshakeAttempts = sockets.length - startCount + 1;
        const details = events.filter((e) => e.kind === "error").map((e) => e.detail);
        console.log(JSON.stringify({ afterPolicyClose, handshakeAttempts, details }));
        """
    )
    expected_attempts = 2
    assert result["afterPolicyClose"] == 1
    assert result["handshakeAttempts"] == expected_attempts
    assert "revoked" in cast("list[str]", result["details"])
    assert "reconnect_stopped" in cast("list[str]", result["details"])


def test_cli1_failed_repair_is_offline() -> None:
    """A failed or rejected re-pair silences the prior phone A and leaves the client offline."""
    result = run_client_js(
        """
        const events = [];
        let callNo = 0;
        global.fetch = async () => {
          callNo += 1;
          if (callNo === 1) return { ok: true, status: 200, json: async () => ({ token: "tA" }) };
          if (callNo === 2) return { ok: false, status: 403, json: async () => ({}) };
          throw new Error("network down");
        };
        const client = window.HomieClient.createHomieClient({
          baseUrl: "http://127.0.0.1:8080",
          onEvent: (e) => events.push(e),
        });
        await client.pair("111-111", "PhoneA");
        client.connect();
        sockets[0]._emit("open");
        const okB = await client.pair("999-999", "PhoneB");
        const stateAfter403 = client.getState();
        sockets[0]._emit("message", {
          data: JSON.stringify({ format: "homie.approval/1", approval_id: "ask-A" }),
        });
        const approvedAfter403 = client.approve({ approval_id: "ask-A" }, { decision: "yes" });
        const okNet = await client.pair("888-888", "PhoneC");
        const stateAfterNet = client.getState();
        const aApprovals = events.filter((e) => e.kind === "approval").length;
        console.log(JSON.stringify({
          okB, stateAfter403, approvedAfter403, okNet, stateAfterNet, aApprovals,
        }));
        """
    )
    assert result == {
        "okB": False,
        "stateAfter403": "offline",
        "approvedAfter403": False,
        "okNet": False,
        "stateAfterNet": "offline",
        "aApprovals": 0,
    }


def test_cli1_last_pair_attempt_wins() -> None:
    """When pair A resolves after pair B, the superseded A response is ignored and B wins."""
    result = run_client_js(
        """
        let resolveA = null;
        let callNo = 0;
        global.fetch = () => {
          callNo += 1;
          if (callNo === 1) {
            return new Promise((r) => {
              resolveA = () => r({ ok: true, status: 200, json: async () => ({ token: "tok-A" }) });
            });
          }
          return Promise.resolve({ ok: true, status: 200, json: async () => ({ token: "tok-B" }) });
        };
        const client = window.HomieClient.createHomieClient({ baseUrl: "http://127.0.0.1:8080" });
        const pA = client.pair("111-111", "A");
        const pB = client.pair("222-222", "B");
        const resB = await pB;
        resolveA();
        const resA = await pA;
        client.connect();
        console.log(JSON.stringify({ resB, resA, proto: sockets[0]?.protocols || [] }));
        """
    )
    assert result["resB"] is True
    assert result["resA"] is False
    assert "homie.token.tok-B" in cast("list[str]", result["proto"])


def test_cli2_revoked_then_pair_shows_only_new_grants() -> None:
    """After revocation and re-pair, only the new phone's grants remain active."""
    result = run_client_js(
        """
        let callNo = 0;
        global.fetch = async () => {
          callNo += 1;
          return { ok: true, status: 200, json: async () => ({ token: `tok-${callNo}` }) };
        };
        const client = window.HomieClient.createHomieClient({ baseUrl: "http://127.0.0.1:8080" });
        await client.pair("111-111", "A");
        client.connect();
        sockets[0]._emit("open");
        sockets[0]._emit("message", {
          data: JSON.stringify({ format: "homie.grant/1", grant_id: "g-old", stopped: false }),
        });
        sockets[0]._emit("close", { code: 1008 });
        await client.pair("222-222", "B");
        client.connect();
        sockets[1]._emit("open");
        sockets[1]._emit("message", {
          data: JSON.stringify({ format: "homie.grant/1", grant_id: "g-new", stopped: false }),
        });
        const stopOld = client.stopGrant("g-old");
        const stopNew = client.stopGrant("g-new");
        console.log(JSON.stringify({ stopOld, stopNew }));
        """
    )
    assert result == {"stopOld": False, "stopNew": True}

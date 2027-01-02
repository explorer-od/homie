"""Tests for the phone page client (006 T08, CLI-1, CLI-2, R10)."""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import cast

from app.client.client import ApprovalChoice, PhoneClient
from contracts.generated.homie_approval_1 import Approval

SAMPLE_AUTH = "-".join(("tok", "phone", "0001"))
CLIENT_JS = Path(__file__).with_name("client.js")


def _node_binary() -> str:
    """Locate the Node binary installed alongside pyright or on PATH."""
    found = shutil.which("node")
    if found:
        return found
    for candidate in Path(sys.prefix).rglob("bin/node"):
        if candidate.is_file():
            return str(candidate)
    raise AssertionError("Node binary not found")


def _run_client_js(scenario_js: str) -> dict[str, object]:
    """Execute the real app/client/client.js in Node with a synthetic WebSocket."""
    harness_js = f"""
const fs = require("fs");
const vm = require("vm");
global.window = {{ location: {{ protocol: "http:", host: "127.0.0.1:8080" }} }};
const sockets = [];
let nextToken = "tok-a";
global.fetch = async () => ({{ ok: true, json: async () => ({{ token: nextToken }}) }});
class FakeWebSocket {{
  static OPEN = 1;
  static CLOSING = 2;
  static CLOSED = 3;
  constructor(url, protocols) {{
    this.url = url;
    this.protocols = protocols;
    this.readyState = 0;
    this.sent = [];
    this.throwOnSend = false;
    this.listeners = {{}};
    sockets.push(this);
  }}
  addEventListener(type, fn) {{
    (this.listeners[type] ||= []).push(fn);
  }}
  _emit(type, evt = {{}}) {{
    if (type === "open") this.readyState = 1;
    for (const fn of this.listeners[type] || []) fn(evt);
  }}
  send(data) {{
    if (this.throwOnSend) throw new Error("socket closing");
    this.sent.push(JSON.parse(data));
  }}
  close() {{
    this.readyState = 2;
  }}
}}
global.WebSocket = FakeWebSocket;
vm.runInThisContext(fs.readFileSync({json.dumps(str(CLIENT_JS))}, "utf8"));
(async () => {{
  {scenario_js}
}})().catch((err) => {{
  console.error(err);
  process.exit(1);
}});
"""
    proc = subprocess.run(
        [_node_binary(), "-e", harness_js],
        check=True,
        capture_output=True,
        text=True,
    )
    return cast("dict[str, object]", json.loads(proc.stdout))


run_client_js = _run_client_js


def _approval(approval_id: str = "ask-1") -> Approval:
    return Approval(
        format="homie.approval/1",
        approval_id=approval_id,
        job_id="job-1",
        title="Shop: price",
        receiver="demo shop",
        details="shampoo",
        undoable=False,
        expires_at=2000,
        offers=["once", "until", "always"],
    )


def test_cli1_approval_is_sent_once_on_double_tap_and_never_queued_offline() -> None:
    """Double-tapping sends once; offline taps are refused and reconnect never retries."""
    sent: list[dict[str, object]] = []
    client = PhoneClient(sent.append)
    assert client.state == "offline"
    assert client.token == ""

    protocols = client.set_paired("patch-phone-1", SAMPLE_AUTH)
    assert protocols == ("homie.v1", f"homie.token.{SAMPLE_AUTH}")
    assert client.token == SAMPLE_AUTH

    # While offline, nothing is sent or treated as a yes (R10).
    approval = _approval("ask-1")
    assert client.approve(approval, ApprovalChoice(decision="yes")) is False
    assert sent == []

    # Come online -> first tap sends once, second tap (double tap) is ignored (CLI-1).
    ev = client.set_state("online")
    assert ev.kind == "state"
    assert ev.state == "online"
    assert (
        client.approve(approval, ApprovalChoice(decision="yes", lasts="always", claim=True)) is True
    )
    assert client.approve(approval, ApprovalChoice(decision="yes")) is False
    assert len(sent) == 1
    assert sent[0]["format"] == "homie.approval/1"
    assert sent[0]["approval_id"] == "ask-1"
    assert sent[0]["decision"] == "yes"
    assert sent[0]["lasts"] == "always"
    assert sent[0]["claim"] is True

    # Disconnect and reconnect after a lost reply -> never retries the approval by itself.
    client.set_state("offline")
    client.set_state("online")
    assert client.approve(approval, ApprovalChoice(decision="yes")) is False
    assert len(sent) == 1


def test_cli2_known_messages_parsed_and_unknown_format_leads_to_please_update() -> None:
    """Known approvals/answers parse cleanly; newer/unknown formats emit please_update."""
    client = PhoneClient(lambda _msg: None)
    approval_ev = client.receive(_approval("ask-2").model_dump())
    assert approval_ev.kind == "approval"
    assert approval_ev.approval is not None
    assert approval_ev.approval.approval_id == "ask-2"

    answer_ev = client.receive(
        {
            "format": "homie.answer/1",
            "request_id": "ask-2",
            "status": "done",
            "shown": "Rs 120",
        }
    )
    assert answer_ev.kind == "answer"
    assert answer_ev.answer is not None
    assert answer_ev.answer.shown == "Rs 120"

    # Newer major version or unknown format -> please_update, never guessed (CLI-2).
    newer = client.receive({"format": "homie.answer/2", "request_id": "ask-2", "status": "done"})
    assert newer.kind == "please_update"
    assert "homie.answer/2" in newer.detail

    # Malformed known formats -> error, never crash or guess.
    broken_answer = client.receive({"format": "homie.answer/1", "status": "invalid_status"})
    assert broken_answer.kind == "error"
    broken_approval = client.receive({"format": "homie.approval/1", "approval_id": ""})
    assert broken_approval.kind == "error"


def test_cli1_browser_client_js_keeps_token_in_memory_and_uses_subprotocols() -> None:
    """The browser client script never uses cookies/sessionStorage/innerHTML and purges tokens."""
    source = CLIENT_JS.read_text(encoding="utf-8")
    for forbidden in ("sessionStorage", "document.cookie", "innerHTML"):
        assert forbidden not in source
    for required in (
        "homie.v1",
        "homie.token.",
        "/pair",
        "homie.approval/1",
        "please_update",
        "removeItem",
    ):
        assert required in source


def test_cli1_late_close_after_repair() -> None:
    """Delayed close from socket A never drops socket B; re-pair resets sent approvals."""
    result = _run_client_js(
        """
        const events = [];
        const client = window.HomieClient.createHomieClient({
          baseUrl: "http://127.0.0.1:8080",
          onEvent: (e) => events.push(e),
        });
        const ask = { approval_id: "ask-1", job_id: "j1", title: "Shop" };
        nextToken = "tok-a";
        await client.pair("111-111", "A");
        client.connect();
        const sockA = sockets[0];
        sockA._emit("open");
        client.disconnect();
        nextToken = "tok-b";
        await client.pair("222-222", "B");
        client.connect();
        const sockB = sockets[1];
        sockB._emit("open");
        // Delayed close from socket A arrives after B is already online.
        sockA._emit("close");
        const stateAfterLateClose = client.getState();
        const firstOnB = client.approve(ask, { decision: "yes" });
        const secondOnB = client.approve(ask, { decision: "yes" });
        const approvalsA = sockA.sent.filter((m) => m.format === "homie.approval/1");
        const approvalsB = sockB.sent.filter((m) => m.format === "homie.approval/1");
        console.log(JSON.stringify({
          stateAfterLateClose,
          firstOnB,
          secondOnB,
          approvalsA: approvalsA.length,
          approvalsB: approvalsB.length,
        }));
        """
    )
    assert result == {
        "stateAfterLateClose": "online",
        "firstOnB": True,
        "secondOnB": False,
        "approvalsA": 0,
        "approvalsB": 1,
    }


def test_cli1_send_during_closing() -> None:
    """Refuses send while closing or throwing, emits explicit error, and never strands ID."""
    result = _run_client_js(
        """
        const events = [];
        const client = window.HomieClient.createHomieClient({
          baseUrl: "http://127.0.0.1:8080",
          onEvent: (e) => events.push(e),
        });
        const askClosing = { approval_id: "ask-closing", job_id: "j1", title: "Shop" };
        const askThrow = { approval_id: "ask-throw", job_id: "j2", title: "Shop" };
        await client.pair("111-111", "Phone");
        client.connect();
        const sock = sockets[0];
        sock._emit("open");
        // 1. Socket is CLOSING (readyState 2) -> must not send, emit error, not strand ID.
        sock.readyState = 2;
        const okWhileClosing = client.approve(askClosing, { decision: "yes" });
        // 2. Socket is OPEN (readyState 1) but send throws -> emit error, not strand ID.
        sock.readyState = 1;
        sock.throwOnSend = true;
        const okWhenThrow = client.approve(askThrow, { decision: "yes" });
        // 3. Recover socket -> both IDs can still be sent once because neither stranded.
        sock.throwOnSend = false;
        const retryClosing = client.approve(askClosing, { decision: "yes" });
        const retryThrow = client.approve(askThrow, { decision: "yes" });
        const approvals = sock.sent.filter((m) => m.format === "homie.approval/1");
        const errors = events.filter((e) => e.kind === "error");
        console.log(JSON.stringify({
          okWhileClosing,
          okWhenThrow,
          retryClosing,
          retryThrow,
          approvalsCount: approvals.length,
          errorCount: errors.length,
        }));
        """
    )
    assert result == {
        "okWhileClosing": False,
        "okWhenThrow": False,
        "retryClosing": True,
        "retryThrow": True,
        "approvalsCount": 2,
        "errorCount": 2,
    }


def _run_reconnect_case(fetch_js: str, closes: int = 5) -> dict[str, object]:
    return _run_client_js(
        f"""
        const events = [];
        let seenUrl = "";
        let seenAuth = "";
        const c = window.HomieClient.createHomieClient({{
          reconnectDelayMs: 5,
          onEvent: (e) => events.push(e),
        }});
        await c.pair("PAIR-1");
        global.fetch = async (url, opts) => {{
          seenUrl = String(url);
          seenAuth = String((opts && opts.headers && opts.headers.Authorization) || "");
          {fetch_js}
        }};
        c.connect();
        for (let i = 0; i < {closes}; i++) {{
          sockets[sockets.length - 1]._emit("close", {{ code: 1006 }});
          await new Promise((r) => setTimeout(r, 80));
        }}
        const stopped = events.some((e) => e.detail === "reconnect_stopped");
        const revoked = events.some((e) => e.detail === "revoked");
        const out = {{ sockets: sockets.length, stopped, revoked, seenUrl, seenAuth }};
        console.log(JSON.stringify(out));
        """
    )


def test_cli1_a3_reconnects_on_outage_and_valid_session_but_stops_on_401() -> None:
    """A3: Keeps reconnecting on network drop or 200 /session, stops immediately on 401 revoked."""
    min_attempts = 5
    outage = _run_reconnect_case('throw new Error("network down");')
    assert outage["stopped"] is False
    assert outage["revoked"] is False
    assert int(str(outage["sockets"])) >= min_attempts

    valid_blip = _run_reconnect_case("return { ok: true, status: 200 };")
    assert valid_blip["stopped"] is False
    assert valid_blip["revoked"] is False
    assert int(str(valid_blip["sockets"])) >= min_attempts

    revoked = _run_reconnect_case("return { ok: false, status: 401 };", closes=1)
    assert revoked["revoked"] is True
    assert revoked["sockets"] == 1
    assert str(revoked["seenUrl"]).endswith("/session")
    assert str(revoked["seenAuth"]).startswith("Bearer ")


def _run_disconnect_during_probe() -> dict[str, object]:
    return _run_client_js(
        """
        let release;
        const opts = { reconnectDelayMs: 5, sessionProbeTimeoutMs: 25 };
        const c = window.HomieClient.createHomieClient(opts);
        await c.pair("PAIR-1");
        global.fetch = () => new Promise((res) => { release = res; });
        c.connect(); sockets[0]._emit("close", { code: 1006 }); await Promise.resolve();
        c.disconnect(); if (release) release({ ok: true, status: 200 });
        await new Promise((r) => setTimeout(r, 60));
        console.log(JSON.stringify({ sockets: sockets.length }));
        """
    )


def _run_repair_during_probe(*, old_ok: bool, old_status: int) -> dict[str, object]:
    ok_js = "true" if old_ok else "false"
    return _run_client_js(
        f"""
        const events = []; let releaseOld = null; let probed = 0;
        const c = window.HomieClient.createHomieClient({{
          reconnectDelayMs: 5, sessionProbeTimeoutMs: 30, onEvent: (e) => events.push(e),
        }});
        await c.pair("PAIR-1");
        global.fetch = (url) => String(url).endsWith("/session")
          ? new Promise((res) => {{ probed += 1; if (!releaseOld) releaseOld = res; }})
          : Promise.resolve({{ ok: true, json: async () => ({{ token: "tok-new" }}) }});
        c.connect(); sockets[0]._emit("close", {{ code: 1006 }}); await Promise.resolve();
        await c.pair("PAIR-2"); c.connect(); sockets[1]._emit("close", {{ code: 1006 }});
        await Promise.resolve();
        if (releaseOld) releaseOld({{ ok: {ok_js}, status: {old_status} }});
        await new Promise((r) => setTimeout(r, 150));
        const revoked = events.some((e) => e.detail === "revoked");
        console.log(JSON.stringify({{ sockets: sockets.length, probed, revoked }}));
        """
    )


def test_cli1_a3_stalled_session_probe_times_out_and_respects_disconnect_and_repair() -> None:
    """Stalled /session probe times out to resume retries; disconnect/re-pair cancel stale waits."""
    stalled = _run_client_js(
        """
        const c = window.HomieClient.createHomieClient({
          reconnectDelayMs: 5,
          sessionProbeTimeoutMs: 25,
        });
        await c.pair("PAIR-1");
        let probed = 0;
        global.fetch = () => { probed += 1; return new Promise(() => {}); };
        c.connect();
        sockets[0]._emit("close", { code: 1006 });
        await new Promise((r) => setTimeout(r, 80));
        console.log(JSON.stringify({ sockets: sockets.length, probed }));
        """
    )
    min_sockets = 2
    assert int(str(stalled["probed"])) >= 1
    assert int(str(stalled["sockets"])) >= min_sockets
    assert _run_disconnect_during_probe()["sockets"] == 1
    min_after_repair = 3
    for old_ok, old_status in ((True, 200), (False, 401)):
        repaired = _run_repair_during_probe(old_ok=old_ok, old_status=old_status)
        assert repaired["revoked"] is False
        assert int(str(repaired["probed"])) >= min_sockets
        assert int(str(repaired["sockets"])) >= min_after_repair

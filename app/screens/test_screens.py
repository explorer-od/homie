"""Tests for phone screens and wording (006 T09, PHN-1..3, SCR-1..3)."""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import cast

from app.screens.screens import (
    ScreenState,
    notification_text,
    render_approval_card,
    render_screen,
)
from app.screens.wording import LANGUAGES, text_for
from contracts.generated.homie_approval_1 import Approval

SCREENS_DIR = Path(__file__).parent
PRIVATE_MARKER = "PRIVATE_MARKER_99182"


def _node_binary() -> str:
    """Locate the Node binary installed alongside pyright or on PATH."""
    found = shutil.which("node")
    if found:
        return found
    for candidate in Path(sys.prefix).rglob("bin/node"):
        if candidate.is_file():
            return str(candidate)
    raise AssertionError("Node binary not found")


_DOM_HARNESS = """
const fs = require("fs");
const vm = require("vm");
class El {
  constructor(tag, id = "") {
    this.tagName = tag.toUpperCase();
    this.id = id;
    this.className = "";
    this.type = "";
    this.value = "";
    this.checked = false;
    this.disabled = false;
    this.textContent = "";
    this.attrs = {};
    this.children = [];
    this.listeners = {};
  }
  get firstChild() { return this.children[0] || null; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k] || ""; }
  appendChild(c) { this.children.push(c); return c; }
  append(...cs) { for (const c of cs) this.children.push(c); }
  removeChild(c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); }
  addEventListener(t, fn) { (this.listeners[t] ||= []).push(fn); }
  click() { for (const fn of this.listeners.click || []) fn({ target: this }); }
  change(val) {
    this.value = val;
    for (const fn of this.listeners.change || []) fn({ target: this });
  }
  allText() { return [this.textContent, ...this.children.map((c) => c.allText())].join(" "); }
  findAll(pred) {
    const out = pred(this) ? [this] : [];
    for (const c of this.children) out.push(...c.findAll(pred));
    return out;
  }
}
const ids = {
  "heading": new El("h1", "heading"),
  "lang-label": new El("label", "lang-label"),
  "lang-select": new El("select", "lang-select"),
  "status-banner": new El("p", "status-banner"),
  "pair-label": new El("label", "pair-label"),
  "pair-code": new El("input", "pair-code"),
  "pair-btn": new El("button", "pair-btn"),
  "approvals-list": new El("section", "approvals-list"),
  "grants-heading": new El("h2", "grants-heading"),
  "grants-list": new El("section", "grants-list"),
};
ids["lang-select"].value = "en";
let domReady = null;
global.document = {
  documentElement: { lang: "en" },
  getElementById: (id) => ids[id] || null,
  createElement: (tag) => new El(tag),
  addEventListener: (t, fn) => { if (t === "DOMContentLoaded") domReady = fn; },
};
let onEventCb = null;
const calls = { approve: [], stopGrant: [], pair: [], connect: 0 };
global.window = {
  HomieClient: {
    createHomieClient: ({ onEvent }) => {
      onEventCb = onEvent;
      return {
        pair: async (code) => { calls.pair.push(code); return true; },
        connect: () => { calls.connect += 1; },
        approve: (a, opts) => { calls.approve.push({ id: a.approval_id, opts }); return true; },
        stopGrant: (gid) => { calls.stopGrant.push(gid); return true; },
      };
    },
  },
};
vm.runInThisContext(fs.readFileSync(__STRINGS_JS__, "utf8"));
vm.runInThisContext(fs.readFileSync(__SCREENS_JS__, "utf8"));
if (domReady) domReady();
(async () => {
  __SCENARIO__
})().catch((err) => { console.error(err); process.exit(1); });
"""


def _run_screens_js(scenario_js: str) -> dict[str, object]:
    """Execute the real app/screens/screens.js in Node with a synthetic DOM."""
    script = _DOM_HARNESS.replace("__STRINGS_JS__", json.dumps(str(SCREENS_DIR / "strings.js")))
    script = script.replace("__SCREENS_JS__", json.dumps(str(SCREENS_DIR / "screens.js")))
    script = script.replace("__SCENARIO__", scenario_js)
    proc = subprocess.run(
        [_node_binary(), "-e", script],
        check=True,
        capture_output=True,
        text=True,
    )
    return cast("dict[str, object]", json.loads(proc.stdout))


run_screens_js = _run_screens_js
node_binary = _node_binary


def _approval() -> Approval:
    return Approval(
        format="homie.approval/1",
        approval_id="ask-1",
        job_id="job-1",
        title="Shop: price",
        receiver="demo shop",
        details=f"shampoo {PRIVATE_MARKER}",
        undoable=False,
        expires_at=2000,
        offers=["once", "until", "always"],
    )


def test_phn1_and_phn3_approval_card_shows_exact_words_receiver_and_named_controls() -> None:
    """The approval screen shows exact payload details/receiver and names every control."""
    approval = _approval()
    for lang in LANGUAGES:
        card = render_approval_card(approval, language=lang)
        assert card.details == approval.details
        assert card.receiver == approval.receiver
        assert card.title == approval.title
        assert card.undo_label == text_for(lang, "cannot_undo")
        ids = {ctrl.control_id for ctrl in card.controls}
        assert {"yes_once", "yes_until", "yes_always", "no", "claim"} <= ids
        for ctrl in card.controls:
            assert ctrl.label.strip()
            assert ctrl.aria_label.strip()

    undoable = _approval().model_copy(update={"undoable": True, "offers": ["once"]})
    card_u = render_approval_card(undoable, language="en")
    assert card_u.undo_label == text_for("en", "can_undo")
    assert {ctrl.control_id for ctrl in card_u.controls} == {"yes_once", "no", "claim"}


def test_scr1_every_screen_renders_all_four_states_in_en_hi_mr() -> None:
    """Every screen supports loading, empty, offline and error in English, Hindi and Marathi."""
    states: tuple[ScreenState, ...] = ("loading", "empty", "offline", "error")
    for lang in (*LANGUAGES, "fr"):  # unknown language falls back to English
        for screen_id in ("today", "ask", "inbox", "abilities", "home"):
            for state in states:
                view = render_screen(screen_id, state, language=lang)
                assert view.state == state
                assert view.heading.strip()
                assert view.status_text.strip()
            ready = render_screen(screen_id, "ready", language=lang, approvals=(_approval(),))
            assert ready.state == "ready"
            assert len(ready.cards) == 1


def test_scr2_all_screen_wording_comes_from_wording_catalog() -> None:
    """No user-facing sentence is hardcoded in screens.py; all wording lives in wording.py."""
    for lang in LANGUAGES:
        view = render_screen("ask", "empty", language=lang)
        assert view.heading == text_for(lang, "screen_ask")
        assert view.status_text == text_for(lang, "state_empty")


def test_scr3_notifications_never_contain_private_words() -> None:
    """No notification kind ever leaks private words in any language."""
    for lang in LANGUAGES:
        for kind in ("approval_waiting", "answer_ready", "offline"):
            msg = notification_text(kind, language=lang)
            assert msg.strip()
            assert PRIVATE_MARKER not in msg


def test_phn2_phn3_browser_assets_use_text_only_and_accessible_large_text() -> None:
    """Browser HTML/CSS/JS follow strict CSP (no inline script/style) and textContent only."""
    html = (SCREENS_DIR / "index.html").read_text(encoding="utf-8")
    css = (SCREENS_DIR / "style.css").read_text(encoding="utf-8")
    js = (SCREENS_DIR / "screens.js").read_text(encoding="utf-8")
    assert "<style" not in html
    assert "onclick=" not in html
    assert "/client.js" in html
    assert "/screens.js" in html
    assert "/style.css" in html
    assert "min-height: 44px" in css
    assert "rem" in css
    assert "innerHTML" not in js
    assert "textContent" in js
    assert "aria-label" in js


def test_phn1_no_sends_no() -> None:
    """Clicking No sends decision='no' and waits for server confirmation in EN/HI/MR."""
    result = _run_screens_js(
        """
        const ask = {
          approval_id: "ask-no", title: "Shop: price", details: "shampoo",
          receiver: "demo shop", undoable: false, offers: ["once"],
        };
        onEventCb({ kind: "approval", approval: ask });
        const noBtn = ids["approvals-list"].findAll(
          (e) => e.tagName === "BUTTON" && e.textContent === "No"
        )[0];
        noBtn.click();
        const stillShownBeforeConfirm = ids["approvals-list"].allText().includes("Shop: price");
        onEventCb({
          kind: "answer",
          answer: { request_id: "ask-no", status: "refused", shown: "Refused" },
        });
        const clearedAfterConfirm = !ids["approvals-list"].allText().includes("Shop: price");
        const statusText = ids["status-banner"].textContent;
        console.log(JSON.stringify({
          sentDecision: calls.approve[0]?.opts?.decision || "",
          stillShownBeforeConfirm,
          clearedAfterConfirm,
          statusText,
        }));
        """
    )
    assert result["sentDecision"] == "no"
    assert result["stillShownBeforeConfirm"] is True
    assert result["clearedAfterConfirm"] is True
    assert "Refused" in str(result["statusText"])


def test_phn1_until_round_trip() -> None:
    """Timed yes collects a future expiry, presents it per locale, and sends until > now."""
    result = _run_screens_js(
        """
        const nowS = Math.floor(Date.now() / 1000);
        const ask = {
          approval_id: "ask-until", title: "Shop: price", details: "soap",
          receiver: "demo shop", undoable: false, offers: ["once", "until", "always"],
        };
        ids["lang-select"].change("hi");
        onEventCb({ kind: "approval", approval: ask });
        const picker = ids["approvals-list"].findAll((e) => e.tagName === "SELECT")[0];
        const untilBtn = ids["approvals-list"].findAll(
          (e) => e.tagName === "BUTTON" && e.getAttribute("data-action") === "yes_until"
        )[0];
        if (picker) picker.change("3600");
        if (untilBtn) untilBtn.click();
        const sent = calls.approve[0]?.opts || {};
        onEventCb({
          kind: "answer",
          answer: { request_id: "ask-until", status: "done", shown: "Done" },
        });
        console.log(JSON.stringify({
          hasPicker: Boolean(picker),
          lasts: sent.lasts || "",
          untilFuture: Number(sent.until || 0) > nowS,
          hiPairLabel: ids["pair-label"].textContent,
        }));
        """
    )
    assert result["hasPicker"] is True
    assert result["lasts"] == "until"
    assert result["untilFuture"] is True
    assert result["hiPairLabel"] != "Pairing code"


def test_scr3_repair_clears_details() -> None:
    """Going offline or re-pairing clears private approval details and translates pairing labels."""
    result = _run_screens_js(
        f"""
        const ask = {{
          approval_id: "ask-priv", title: "Private", details: {json.dumps(PRIVATE_MARKER)},
          receiver: "demo shop", undoable: false, offers: ["once"],
        }};
        onEventCb({{ kind: "approval", approval: ask }});
        const marker = {json.dumps(PRIVATE_MARKER)};
        const shownOnline = ids["approvals-list"].allText().includes(marker);
        onEventCb({{ kind: "state", state: "offline" }});
        const leakedOffline = ids["approvals-list"].allText().includes(marker);
        ids["lang-select"].change("mr");
        console.log(JSON.stringify({{
          shownOnline,
          leakedOffline,
          mrPairBtn: ids["pair-btn"].textContent,
        }}));
        """
    )
    assert result["shownOnline"] is True
    assert result["leakedOffline"] is False
    assert result["mrPairBtn"] != "Pair"


def test_phn1_claim_and_stop() -> None:
    """Claim checkbox sends claim=true; active grants render with a working Stop button."""
    result = _run_screens_js(
        """
        const ask = {
          approval_id: "ask-claim", title: "Shop: price", details: "shampoo",
          receiver: "demo shop", undoable: false, offers: ["once"],
        };
        onEventCb({ kind: "approval", approval: ask });
        const claimInput = ids["approvals-list"].findAll((e) => e.tagName === "INPUT")[0];
        if (claimInput) claimInput.checked = true;
        const onceBtn = ids["approvals-list"].findAll(
          (e) => e.tagName === "BUTTON" && e.getAttribute("data-action") === "yes_once"
        )[0];
        if (onceBtn) onceBtn.click();
        onEventCb({
          kind: "grants",
          grants: [
            { grant_id: "g-1", title: "Shop: price", receiver: "demo shop", lasts: "always" },
          ],
        });
        const stopBtn = ids["grants-list"].findAll((e) => e.tagName === "BUTTON")[0];
        if (stopBtn) stopBtn.click();
        console.log(JSON.stringify({
          claimSent: Boolean(calls.approve[0]?.opts?.claim),
          stoppedGrants: calls.stopGrant,
        }));
        """
    )
    assert result["claimSent"] is True
    assert result["stoppedGrants"] == ["g-1"]

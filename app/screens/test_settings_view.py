"""Tests for phone settings view, real page reset and wire family-edit refusal (015 T07)."""

import json
import socket
import subprocess
import sys
import time
from http import HTTPStatus
from pathlib import Path
from typing import cast

from playwright.sync_api import Browser, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from app.screens.settings_view import (
    SESSION_FALLBACK_S,
    Viewer,
    can_edit_scope,
    render_settings_screen,
    reset_override,
)
from app.screens.test_screens import node_binary
from app.screens.wording import LANGUAGES, text_for
from contracts.generated.homie_preferences_1 import Preferences, PreferencesBindingsItem

ROOT = Path(__file__).resolve().parent.parent.parent
SCREENS_DIR = Path(__file__).parent
MASTER = "test-master-secret-settings-015-1"
SESSION_600 = 600
SESSION_900 = 900

_MEMBER_SERVER = """
import sys
from pathlib import Path
from aiohttp import web
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.preferences import SettingsRecord
from contracts.generated.homie_preferences_1 import Preferences, PreferencesBindingsItem
from harness.runner.job_types import JobConfig

data_dir, port, key = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
data_dir.mkdir(exist_ok=True)
settings = Settings(
    host="127.0.0.1", port=port, data_dir=data_dir, master_key=key,
    bootstrap_home="home-set", engine=EngineSettings(kind="off", config=JobConfig()),
)
rt = HomieRuntime(settings, store=FakeStore(), clock=FakeClock(1000.0))
SettingsRecord(rt.records, "home-set", None).save(
    Preferences(
        format="homie.preferences/1",
        revision=0,
        bindings=[PreferencesBindingsItem(slot="shopping", reference="list.family")],
    )
)
c1 = rt.front_door.issue_code("home-set", member="asha")
c2 = rt.front_door.issue_code("home-set", member="asha")
print(f"MEMBER_CODE {c1} {c2}", flush=True)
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


def test_scr1_and_scr2_settings_view_member_id_sources_reset_and_en_hi_mr() -> None:
    """Member identity scopes edits; effective rows show source; reset inherits family default."""
    assert can_edit_scope(Viewer("admin", "m-adm"), "family") is True
    assert can_edit_scope(Viewer("member", "m-1"), "family") is False
    assert can_edit_scope(Viewer("member", "m-1"), "personal", target_member_id="m-1") is True
    assert can_edit_scope(Viewer("member", "m-1"), "personal", target_member_id="m-2") is False
    assert can_edit_scope(Viewer("member", ""), "personal", target_member_id="") is False
    assert can_edit_scope(Viewer("patch", "m-1"), "personal", target_member_id="m-1") is False

    family = Preferences(
        format="homie.preferences/1",
        revision=1,
        language="hi",
        session_seconds=SESSION_600,
        bindings=[
            PreferencesBindingsItem(slot="shopping", reference="list.family"),
            PreferencesBindingsItem(slot="music", reference="radio.family"),
        ],
    )
    personal = Preferences(
        format="homie.preferences/1",
        revision=2,
        language="mr",
        session_seconds=SESSION_900,
        bindings=[PreferencesBindingsItem(slot="shopping", reference="cart.asha")],
    )
    for lang in LANGUAGES:
        view = render_settings_screen(
            viewer=Viewer("member", "m-1"),
            family=family,
            personal=personal,
            target_member_id="m-1",
            language=lang,
        )
        assert view.active_environment == "personal"
        assert view.can_edit_family is False
        assert view.can_edit_personal is True
        assert view.language_value == "mr"
        assert view.language_source == "personal"
        assert view.session_seconds == SESSION_900
        by_slot = {entry.slot: entry for entry in view.entries}
        assert by_slot["shopping"].source == "personal"
        assert by_slot["shopping"].source_label == text_for(lang, "source_personal")
        assert by_slot["shopping"].can_reset is True
        assert by_slot["music"].source == "family"
        assert by_slot["music"].can_reset is False

    cleared = reset_override(personal, "shopping")
    assert cleared.bindings == []
    fam_only = render_settings_screen(viewer=Viewer("admin", "m-adm"), family=family, personal=None)
    assert fam_only.session_seconds == SESSION_600
    empty = Preferences(format="homie.preferences/1", revision=0)
    default_view = render_settings_screen(
        viewer=Viewer("admin", "m-adm"), family=empty, personal=None
    )
    assert default_view.language_source == "default"
    assert default_view.session_seconds == SESSION_FALLBACK_S


_RESET_HARNESS = """
const fs = require("fs");
const vm = require("vm");
class El {
  constructor(tag, id = "") {
    this.tagName = tag.toUpperCase(); this.id = id; this.className = "";
    this.value = ""; this.textContent = ""; this.attrs = {};
    this.children = []; this.listeners = {};
  }
  get firstChild() { return this.children[0] || null; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k] || ""; }
  appendChild(c) { this.children.push(c); return c; }
  append(...cs) { for (const c of cs) this.children.push(c); }
  removeChild(c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); }
  addEventListener(t, fn) { (this.listeners[t] ||= []).push(fn); }
  click() { for (const fn of this.listeners.click || []) fn({ target: this }); }
  allText() { return [this.textContent, ...this.children.map((c) => c.allText())].join(" "); }
  findAll(pred) {
    const out = pred(this) ? [this] : [];
    for (const c of this.children) out.push(...c.findAll(pred));
    return out;
  }
}
const ids = {
  "heading": new El("h1"), "lang-label": new El("label"), "lang-select": new El("select"),
  "status-banner": new El("p"), "pair-label": new El("label"), "pair-code": new El("input"),
  "pair-btn": new El("button"), "approvals-list": new El("section"),
  "grants-heading": new El("h2"), "grants-list": new El("div"),
  "settings-heading": new El("h2"), "settings-list": new El("div"),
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
const saved = [];
global.window = {
  HomieClient: {
    createHomieClient: ({ onEvent }) => {
      onEventCb = onEvent;
      return {
        pair: async () => true, connect: () => {}, refresh: () => true,
        approve: () => true, stopGrant: () => true,
        savePreferences: (prefs, scope) => { saved.push({ prefs, scope }); return true; },
      };
    },
  },
};
vm.runInThisContext(fs.readFileSync(__STRINGS_JS__, "utf8"));
vm.runInThisContext(fs.readFileSync(__SCREENS_JS__, "utf8"));
if (domReady) domReady();
const fam = {
  format: "homie.preferences/1", revision: 1,
  bindings: [{ slot: "shopping", reference: "list.family" }],
};
onEventCb({
  kind: "settings",
  family: fam,
  personal: {
    format: "homie.preferences/1", revision: 2,
    bindings: [{ slot: "shopping", reference: "cart.asha" }],
  },
});
const resetBtn = ids["settings-list"].findAll(
  (e) => e.getAttribute("data-action") === "reset_slot"
)[0];
if (resetBtn) resetBtn.click();
const beforeServer = ids["settings-list"].allText();
onEventCb({
  kind: "settings",
  family: fam,
  personal: { format: "homie.preferences/1", revision: 3, bindings: [] },
});
console.log(JSON.stringify({
  hadResetBtn: Boolean(resetBtn),
  savedCount: saved.length,
  savedBindings: saved[0]?.prefs?.bindings || null,
  savedScope: saved[0]?.scope || "",
  beforeServer,
  afterText: ids["settings-list"].allText(),
}));
"""


def test_scr1_member_resets_on_the_page() -> None:
    """Clicking Reset waits for server confirmation and then displays the family default."""
    script = _RESET_HARNESS.replace(
        "__STRINGS_JS__", json.dumps(str(SCREENS_DIR / "strings.js"))
    ).replace("__SCREENS_JS__", json.dumps(str(SCREENS_DIR / "screens.js")))
    proc = subprocess.run([node_binary(), "-e", script], check=True, capture_output=True, text=True)
    result = cast("dict[str, object]", json.loads(proc.stdout))
    assert result["hadResetBtn"] is True
    assert result["savedCount"] == 1
    assert result["savedBindings"] == []
    assert result["savedScope"] == "personal"
    assert "cart.asha" in str(result["beforeServer"])
    assert "list.family" in str(result["afterText"])


def test_scr2_member_cannot_save_family_settings_over_the_wire(tmp_path: Path) -> None:
    """In a real Playwright browser, a member's family settings edit is refused over the wire."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", _MEMBER_SERVER, str(tmp_path / "data"), str(port), MASTER],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None
        line = proc.stdout.readline()
        assert line.startswith("MEMBER_CODE ")
        member_code = line.strip().split()[1]
        time.sleep(0.3)
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                resp = page.goto(f"{base}/")
                assert resp is not None
                assert resp.status == HTTPStatus.OK
                outcome = page.evaluate(
                    """async (code) => {
                    const answers = [];
                    const client = window.HomieClient.createHomieClient({
                      onEvent: (e) => { if (e.kind === "answer") answers.push(e.answer); },
                    });
                    await client.pair(code, "AshaPhone");
                    client.connect();
                    for (let i = 0; i < 40 && client.getState() !== "online"; i++) {
                      await new Promise((r) => setTimeout(r, 50));
                    }
                    if (typeof client.savePreferences !== "function") return { hasFn: false };
                    const fam = {
                      format: "homie.preferences/1", revision: 0,
                      bindings: [{ slot: "shopping", reference: "list.hack" }],
                    };
                    const pers = {
                      format: "homie.preferences/1", revision: 0,
                      bindings: [{ slot: "shopping", reference: "cart.asha" }],
                    };
                    client.savePreferences(fam, "family");
                    client.savePreferences(pers, "personal");
                    for (let i = 0; i < 40 && answers.length < 2; i++) {
                      await new Promise((r) => setTimeout(r, 50));
                    }
                    return { hasFn: true, statuses: answers.map((a) => a.status) };
                  }""",
                    member_code,
                )
                assert outcome == {"hasFn": True, "statuses": ["refused", "done"]}
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


_SAVE_PERSONAL_JS = """async (code) => {
  const answers = [];
  const client = window.HomieClient.createHomieClient({
    onEvent: (e) => { if (e.kind === "answer") answers.push(e.answer); },
  });
  await client.pair(code, "Asha1");
  client.connect();
  for (let i = 0; i < 40 && client.getState() !== "online"; i++) {
    await new Promise((r) => setTimeout(r, 50));
  }
  client.savePreferences({
    format: "homie.preferences/1", revision: 0,
    bindings: [{ slot: "shopping", reference: "cart.asha" }],
  }, "personal");
  for (let i = 0; i < 40 && answers.length < 1; i++) {
    await new Promise((r) => setTimeout(r, 50));
  }
  client.disconnect();
  return answers[0]?.status || "";
}"""


def test_scr1_member_sees_saved_settings_and_their_source(tmp_path: Path) -> None:
    """Pair, save personal override, reload, see value + Personal in UI, then Reset on page."""
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [sys.executable, "-c", _MEMBER_SERVER, str(tmp_path / "data"), str(port), MASTER],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert proc.stdout is not None
        parts = proc.stdout.readline().strip().split()
        assert parts[0] == "MEMBER_CODE"
        code1, code2 = parts[1], parts[2]
        time.sleep(0.3)
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.goto(f"{base}/")
                assert page.evaluate(_SAVE_PERSONAL_JS, code1) == "done"

                page.reload()
                page.fill("#pair-code", code2)
                page.click("#pair-btn")
                page.locator("#settings-list").get_by_text("cart.asha").wait_for(timeout=5000)
                shown = page.locator("#settings-list").inner_text()
                assert "cart.asha" in shown
                assert "Personal" in shown

                page.locator("#settings-list button[data-action='reset_slot']").click()
                page.locator("#settings-list").get_by_text("list.family").wait_for(timeout=5000)
                after = page.locator("#settings-list").inner_text()
                assert "list.family" in after
                assert "Family" in after
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


MEMBER_SERVER = _MEMBER_SERVER


def test_scr2_unauthorized_view_hides_personal_settings() -> None:
    """A patch or mismatched member never sees private personal bindings or reset controls."""
    family = Preferences(
        format="homie.preferences/1",
        revision=1,
        bindings=[PreferencesBindingsItem(slot="shopping", reference="list.family")],
    )
    personal = Preferences(
        format="homie.preferences/1",
        revision=2,
        bindings=[PreferencesBindingsItem(slot="shopping", reference="private.cart")],
    )
    for viewer in (Viewer("patch", ""), Viewer("member", "m-ravi")):
        view = render_settings_screen(
            viewer=viewer, family=family, personal=personal, target_member_id="m-asha"
        )
        assert view.active_environment == "family"
        assert view.can_edit_personal is False
        assert all(entry.value != "private.cart" for entry in view.entries)
        assert all(entry.can_reset is False for entry in view.entries)

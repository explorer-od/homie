"""The phone page says what is true: codes, waiting questions, times and settings (015 T10)."""

import json
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from app.screens.test_screens import run_screens_js
from app.screens.test_screens_browser import MASTER, ROOT
from app.screens.test_settings_view import MEMBER_SERVER


def _launch_browser(pw: Playwright) -> Browser:
    """Playwright's own Chromium, or the Chrome that the build machine has."""
    try:
        return pw.chromium.launch()
    except PlaywrightError:
        return pw.chromium.launch(channel="chrome")


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


_REJECTING = """
const origCreate = window.HomieClient.createHomieClient;
window.HomieClient.createHomieClient = ({ onEvent }) => ({
  ...origCreate({ onEvent }),
  pair: async () => { onEvent({ kind: "error", detail: "__DETAIL__" }); return false; },
  disconnect: () => {},
});
if (domReady) domReady();
ids["lang-select"].change("__LANG__");
ids["pair-btn"].click();
await new Promise((r) => setTimeout(r, 10));
console.log(JSON.stringify({ banner: ids["status-banner"].textContent }));
"""

_SETTINGS_IDS = """
for (const [id, tag] of [
  ["setting-scope", "select"], ["setting-slot", "input"], ["setting-ref", "input"],
  ["setting-lang", "select"], ["setting-session", "input"], ["setting-save-btn", "button"],
  ["settings-list", "div"],
]) ids[id] = new El(tag, id);
ids["setting-scope"].value = "personal";
const saved = [];
const origCreate = window.HomieClient.createHomieClient;
window.HomieClient.createHomieClient = ({ onEvent }) => ({
  ...origCreate({ onEvent }),
  savePreferences: (prefs, scope) => { saved.push({ prefs, scope }); return true; },
});
domReady();
onEventCb({ kind: "state", state: "online" });
onEventCb({
  kind: "settings",
  family: { format: "homie.preferences/1", revision: 1, language: "en", bindings: [] },
  personal: { format: "homie.preferences/1", revision: 1, language: "", bindings: [] },
});
"""


def _banner(detail: str, language: str = "en") -> str:
    js = _REJECTING.replace("__DETAIL__", detail).replace("__LANG__", language)
    return str(run_screens_js(js)["banner"])


@pytest.mark.parametrize("language", ["en", "hi", "mr"])
def test_scr1_a_refused_code_is_not_called_a_connection_problem(language: str) -> None:
    """A used code, too many tries and no connection each get their own words."""
    used = _banner("pair_failed_401", language)
    limited = _banner("pair_failed_429", language)
    offline = _banner("pair_network_error", language)
    assert len({used, limited, offline}) == len(("used", "limited", "offline"))
    if language == "en":
        assert "code" in used
        assert "used" in used
        assert "minute" in limited
        assert offline == "Offline. Reconnect before answering."
        assert _banner("pair_failed_503") == offline


def test_scr1_a_phone_that_is_not_connected_does_not_say_nothing_waits() -> None:
    """Only a connected phone can know that nothing waits."""
    result = run_screens_js(
        """
        const before = ids["approvals-list"].allText();
        onEventCb({ kind: "state", state: "connecting" });
        const connecting = ids["approvals-list"].allText();
        onEventCb({ kind: "state", state: "online" });
        const online = ids["approvals-list"].allText();
        onEventCb({ kind: "state", state: "offline" });
        const offline = ids["approvals-list"].allText();
        console.log(JSON.stringify({ before, connecting, online, offline }));
        """
    )
    for state in ("before", "connecting", "offline"):
        assert "Nothing waiting" not in str(result[state])
        assert "Connect this phone" in str(result[state])
    assert "Nothing waiting right now." in str(result["online"])


def test_phn1_the_chosen_end_time_is_the_same_everywhere_on_the_card() -> None:
    """A card drawn again later still shows one end time, before and after a new choice."""
    result = run_screens_js(
        """
        let fakeNow = 1700000000000;
        Date.now = () => fakeNow;
        onEventCb({ kind: "state", state: "online" });
        const ask = (id) => onEventCb({ kind: "approval", approval: {
          approval_id: id, title: "Check price", details: "soap", offers: ["once", "until"],
        }});
        ask("ask-1");
        const read = () => {
          const card = ids["approvals-list"].children[0];
          const sel = card.findAll((n) => n.tagName === "SELECT")[0];
          const opt = sel.children.find((o) => o.value === String(sel.value));
          const at = card.children.indexOf(sel);
          return { option: opt.textContent, preview: card.children[at + 1].textContent, sel };
        };
        const first = read();
        fakeNow += 600 * 1000;
        ask("ask-2");
        const redrawn = read();
        redrawn.sel.change("900");
        const chosen = read();
        console.log(JSON.stringify([first, redrawn, chosen].map(
          ({ option, preview }) => ({ option, preview })
        )));
        """
    )
    first, redrawn, chosen = json.loads(json.dumps(result))
    for card in (first, redrawn, chosen):
        assert card["preview"] in card["option"]
    assert first["preview"] == redrawn["preview"]
    assert chosen["preview"] != first["preview"]


@pytest.mark.parametrize(
    ("fill", "words"),
    [
        ("", "Nothing to save"),
        ('ids["setting-slot"].value = "shopping";', "both"),
        ('ids["setting-ref"].value = "list.family";', "both"),
        ('ids["setting-session"].value = "999999";', "3600"),
        ('ids["setting-session"].value = "-1";', "3600"),
        ('ids["setting-session"].value = "1.5";', "3600"),
    ],
)
def test_scr1_a_setting_that_cannot_be_saved_is_not_sent(fill: str, words: str) -> None:
    """An empty, half filled or impossible form is explained and nothing is sent."""
    result = run_screens_js(
        _SETTINGS_IDS
        + fill
        + """
        ids["setting-save-btn"].click();
        const refused = { n: saved.length, banner: ids["status-banner"].textContent };
        const complete = [
          { "setting-slot": "shopping", "setting-ref": "list.family" },
          { "setting-lang": "mr" }, { "setting-session": "0" }, { "setting-session": "3600" },
        ];
        for (const one of complete) {
          for (const id of ["setting-slot", "setting-ref", "setting-lang", "setting-session"])
            ids[id].value = one[id] || "";
          ids["setting-save-btn"].click();
        }
        console.log(JSON.stringify({ ...refused, sent: saved.length }));
        """
    )
    assert result["n"] == 0
    assert result["sent"] == len(("slot and value", "language", "no session", "longest session"))
    assert words in str(result["banner"])


def test_phn1_a_question_closed_elsewhere_is_told_until_the_next_one() -> None:
    """A card that closes by itself says so in the page's language, but not over a new card."""
    result = run_screens_js(
        """
        ids["lang-select"].change("mr");
        onEventCb({ kind: "state", state: "online" });
        const ask = (id) => onEventCb({ kind: "approval", approval: {
          approval_id: id, title: "Check price", details: "soap", offers: ["once"],
        }});
        const answer = (id, shown) => onEventCb({
          kind: "answer", answer: { request_id: id, status: "done", shown },
        });
        const banner = () => ids["status-banner"].textContent;
        ask("ask-1");
        answer("ask-1", "This question is closed.");
        const closed = banner();
        ask("ask-2");
        const next = banner();
        ids["approvals-list"].findAll((n) => n.attrs["data-action"] === "yes_once")[0].click();
        answer("ask-2", "Rs 120");
        ask("ask-3");
        console.log(JSON.stringify({ closed, next, own: banner() }));
        """
    )
    assert result["closed"] == "हा प्रश्न आता बंद झाला आहे."
    assert result["next"] == ""
    assert result["own"] == "Rs 120"


def _choices(page: Page) -> str:
    return " ".join(page.locator("#setting-scope option, #setting-lang option").all_inner_texts())


def test_scr2_every_choice_follows_the_language_and_a_used_code_says_so(tmp_path: Path) -> None:
    """In a real browser the settings choices are translated and a used code is explained."""
    port = _free_port()
    proc = subprocess.Popen(
        [sys.executable, "-c", MEMBER_SERVER, str(tmp_path / "data"), str(port), MASTER],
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
                page.goto(f"http://127.0.0.1:{port}/")
                english = _choices(page)
                assert "Same as family" in english
                for language in ("hi", "mr"):
                    page.select_option("#lang-select", language)
                    shown = _choices(page)
                    for word in ("Personal", "Family", "Same as family", "Inherit"):
                        assert word not in shown
                    label = page.get_attribute("#setting-session", "placeholder")
                    assert label != "Session (s)"
                page.select_option("#lang-select", "en")
                assert _choices(page) == english
                page.fill("#pair-code", code)
                page.click("#pair-btn")
                page.get_by_text("Nothing waiting right now.").wait_for(timeout=5000)
                page.reload()
                page.fill("#pair-code", code)
                page.click("#pair-btn")
                page.locator("#status-banner").get_by_text("used").wait_for(timeout=5000)
                assert page.get_by_text("Nothing waiting right now.").count() == 0
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)

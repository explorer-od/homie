"""End-to-end Everyday Household journey across SQLCipher restart and two homes (018 T06)."""

import asyncio
import socket
import subprocess
import sys
import time
from pathlib import Path

import aiohttp
from playwright.sync_api import Browser, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

ROOT = Path(__file__).resolve().parent.parent.parent
MASTER = "journey-everyday-household-key-018"
HTTP_OK = 200
HTTP_UNAUTHORIZED = 401
HTTP_FORBIDDEN = 403
MIN_TOKEN_LEN = 16
HEALTH_TIMEOUT_S = 10.0

_SERVER_SCRIPT = """
import sys
from pathlib import Path
from aiohttp import web
from contracts.generated.homie_item_1 import Item
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.ports.clock import FakeClock

data_dir, port, key, mode, clock_s = (
    Path(sys.argv[1]),
    int(sys.argv[2]),
    sys.argv[3],
    sys.argv[4],
    float(sys.argv[5]),
)
data_dir.mkdir(exist_ok=True)
settings = Settings(
    host="127.0.0.1",
    port=port,
    data_dir=data_dir,
    master_key=key,
    bootstrap_home="home-main",
    named_homes=("home-main", "home-other"),
)
rt = HomieRuntime(settings, clock=FakeClock(clock_s))
if mode == "boot":
    for manifest in ("items/skills/lists/item.json", "items/skills/reminders/item.json"):
        item = Item.model_validate_json((Path.cwd() / manifest).read_text(encoding="utf-8"))
        for hid in ("home-main", "home-other"):
            rt.registry.install(hid, item)
            rt.registry.switch_on(hid, item.id)
    p_kitchen = rt.front_door.issue_code("home-main")
    p_night = rt.front_door.issue_code("home-main")
    a_main = rt.front_door.issue_code("home-main", approver=True)
    m_rev = rt.front_door.issue_code("home-main", member="revoked-user")
    p_other = rt.front_door.issue_code("home-other")
    print(f"CODES {p_kitchen} {p_night} {a_main} {m_rev} {p_other}", flush=True)
else:
    if len(sys.argv) > 6 and sys.argv[6]:
        rt.front_door.remove("home-main", sys.argv[6])
    a_restart = rt.front_door.issue_code("home-main", approver=True)
    print(f"CODES {a_restart}", flush=True)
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


def _start_server(
    data_dir: Path, port: int, mode: str, clock_s: float, *, revoke_id: str = ""
) -> tuple[subprocess.Popen[str], list[str]]:
    cmd = [
        sys.executable,
        "-c",
        _SERVER_SCRIPT,
        str(data_dir),
        str(port),
        MASTER,
        mode,
        str(clock_s),
    ]
    if revoke_id:
        cmd.append(revoke_id)
    proc = subprocess.Popen(
        cmd,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert proc.stdout is not None
    line = proc.stdout.readline().strip()
    if not line.startswith("CODES "):
        err = proc.stderr.read() if proc.stderr else ""
        proc.kill()
        raise RuntimeError(f"server failed to boot: {line!r} stderr={err!r}")
    deadline = time.monotonic() + HEALTH_TIMEOUT_S
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                break
        except OSError:
            time.sleep(0.05)
    return proc, line.split()[1:]


async def _pair_patch(base: str, code: str, label: str, parts: list[str]) -> tuple[str, str]:
    payload = Pair(format="homie.pair/1", code=code, label=label, parts=parts).model_dump()
    async with (
        aiohttp.ClientSession() as session,
        session.post(f"{base}/pair", json=payload) as resp,
    ):
        assert resp.status == HTTP_OK
        data = await resp.json()
        return str(data["patch_id"]), str(data["token"])


async def _ask_patch(base: str, token: str, req_id: str, text: str) -> Answer:
    headers = {"Authorization": f"Bearer {token}"}
    req = Request(format="homie.request/1", request_id=req_id, text=text, language="en", held=True)
    async with (
        aiohttp.ClientSession() as session,
        session.ws_connect(f"{base}/ws", headers=headers) as ws,
    ):
        await ws.send_str(req.model_dump_json())
        msg = await ws.receive_json(timeout=5.0)
        return Answer.model_validate(msg)


async def _wait_due_reminder(base: str, token: str) -> Answer:
    headers = {"Authorization": f"Bearer {token}"}
    hello = Hello(format="homie.hello/1", working_parts=["mic", "speaker"])
    async with (
        aiohttp.ClientSession() as session,
        session.ws_connect(f"{base}/ws", headers=headers) as ws,
    ):
        await ws.send_str(hello.model_dump_json())
        msg = await ws.receive_json(timeout=5.0)
        return Answer.model_validate(msg)


def _verify_phone_flow(base: str, admin_code: str) -> str:
    """Pair admin, verify reload persistence, edit list, add member + personal patch."""
    with sync_playwright() as pw:
        browser = _launch_browser(pw)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.goto(f"{base}/")
            page.fill("#pair-code", admin_code)
            page.click("#pair-btn")
            page.locator("#lists-collection-select option[value='shopping']").wait_for(
                state="attached", timeout=5000
            )
            page.select_option("#lists-collection-select", "shopping")
            page.locator("#lists-items").get_by_text("milk").wait_for(timeout=5000)
            assert page.input_value("#pair-code") == ""
            # R1: Reload keeps admin phone paired without re-entering code.
            page.reload()
            page.locator("#lists-collection-select option[value='shopping']").wait_for(
                state="attached", timeout=5000
            )
            page.select_option("#lists-collection-select", "shopping")
            page.locator("#lists-items").get_by_text("milk").wait_for(timeout=5000)
            # R3: Add eggs from phone; other home's rice must never appear.
            page.fill("#list-add-input", "eggs")
            page.click("#list-add-btn")
            page.locator("#lists-items").get_by_text("eggs").wait_for(timeout=5000)
            assert "rice" not in page.locator("#lists-items").inner_text()
            # R4: Create member pairing code for asha, pair her phone, then assign nightstand.
            page.fill("#member-name-input", "asha")
            page.click("#member-code-btn")
            page.locator("#member-code-output").get_by_text("Pairing code:").wait_for(timeout=5000)
            code_text = page.locator("#member-code-output").inner_text()
            asha_code = code_text.split(":", 1)[1].strip()
            pair_payload = Pair(
                format="homie.pair/1", code=asha_code, label="asha-phone", parts=["screen"]
            ).model_dump()
            pair_resp = page.request.post(f"{base}/pair", data=pair_payload)
            assert pair_resp.status == HTTP_OK
            asha_tok = str(pair_resp.json()["token"])
            page.reload()
            page.locator("#patches-list").get_by_text("nightstand").wait_for(timeout=5000)
            page.locator("#patches-list select").last.select_option("asha")
            page.locator("#patches-list").get_by_role("button", name="Assign personal").last.click()
            page.locator("#patches-list").get_by_text("Personal: asha").wait_for(timeout=5000)
            # R1: Sign Out clears private lists and the real localStorage key (homie_phone_token).
            before_tok = page.evaluate("() => localStorage.getItem('homie_phone_token')")
            assert isinstance(before_tok, str)
            assert len(before_tok) >= MIN_TOKEN_LEN
            page.click("#sign-out-btn")
            assert page.locator("#lists-items").inner_text().strip() == ""
            assert page.evaluate("() => localStorage.getItem('homie_phone_token')") is None
            page.reload()
            assert page.evaluate("() => localStorage.getItem('homie_phone_token')") is None
            assert page.locator("#lists-items").inner_text().strip() == ""
            return asha_tok
        finally:
            browser.close()


async def _verify_restart_auth(base: str, admin_code: str, asha_tok: str, revoked_tok: str) -> None:
    _, admin_tok = await _pair_patch(base, admin_code, "admin-restart", ["screen"])
    async with aiohttp.ClientSession() as s:
        async with s.get(f"{base}/patches", headers={"Authorization": f"Bearer {admin_tok}"}) as r:
            assert r.status == HTTP_OK
            data = await r.json()
            night = next(p for p in data["patches"] if p["label"] == "nightstand")
            assert night["personal"] is True
            assert night["people"] == ["asha"]
        async with s.get(f"{base}/patches", headers={"Authorization": f"Bearer {asha_tok}"}) as r:
            assert r.status == HTTP_FORBIDDEN
        async with s.get(
            f"{base}/session", headers={"Authorization": f"Bearer {revoked_tok}"}
        ) as r:
            assert r.status == HTTP_UNAUTHORIZED


def test_jrn_018_everyday_household_end_to_end_across_restart_and_two_homes(
    tmp_path: Path,
) -> None:
    """018 T06: Real server + SQLCipher + patches + Playwright phone cover R1-R6 across restart."""
    data_dir = tmp_path / "data"
    port1 = _free_port()
    base1 = f"http://127.0.0.1:{port1}"
    t0 = 1_798_718_400.0
    proc1, codes = _start_server(data_dir, port1, "boot", t0)
    try:
        p_kitchen, p_night, a_main, m_rev, p_other = codes
        _, tok_kitchen = asyncio.run(_pair_patch(base1, p_kitchen, "kitchen", ["mic", "speaker"]))
        asyncio.run(_pair_patch(base1, p_night, "nightstand", ["mic", "speaker"]))
        rev_id, rev_tok = asyncio.run(_pair_patch(base1, m_rev, "revoked-phone", ["screen"]))
        _, tok_other = asyncio.run(_pair_patch(base1, p_other, "other-kitchen", ["mic", "speaker"]))

        # R2 + R5: Patch adds list items, sets timer, and second home writes isolated item.
        assert asyncio.run(_ask_patch(base1, tok_kitchen, "r1", "milk is over")).status == "done"
        assert asyncio.run(_ask_patch(base1, tok_other, "o1", "rice is over")).status == "done"
        assert (
            asyncio.run(_ask_patch(base1, tok_kitchen, "r2", "set a timer for 1 minute tea")).status
            == "done"
        )
        asha_tok = _verify_phone_flow(base1, a_main)
        assert len(asha_tok) >= MIN_TOKEN_LEN
    finally:
        proc1.terminate()
        proc1.wait(timeout=5)

    # Restart server 60s later: persisted list, personal patch, due reminder, and revocation hold.
    port2 = _free_port()
    base2 = f"http://127.0.0.1:{port2}"
    proc2, restart_codes = _start_server(data_dir, port2, "restart", t0 + 60.0, revoke_id=rev_id)
    try:
        due = asyncio.run(_wait_due_reminder(base2, tok_kitchen))
        assert due.status == "done"
        assert "Reminder due: tea." in due.spoken
        listed = asyncio.run(_ask_patch(base2, tok_kitchen, "r3", "show the list"))
        assert listed.status == "done"
        assert "milk" in listed.spoken
        assert "eggs" in listed.spoken
        assert "rice" not in listed.spoken
        asyncio.run(_verify_restart_auth(base2, restart_codes[0], asha_tok, rev_tok))
    finally:
        proc2.terminate()
        proc2.wait(timeout=5)

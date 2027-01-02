"""End-to-end journey for Spec 019 R1-R7 across EN/HI/MR, two homes, and SQLCipher restart."""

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
MASTER = "journey-clear-answers-019-key"
_HTTP_OK = 200
_HTTP_CONFLICT = 409
_ONE_SECOND = 1.0
_TWO_CARDS = 2
_HEALTH_TIMEOUT_S = 10.0

_SERVER_SCRIPT = """
import sys
from pathlib import Path
from aiohttp import web
from contracts.generated.homie_item_1 import Item
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.app.test_engine_support import FIND, SHOP, FakeEngine, FakeTools
from harness.app.wiring import EngineLinks
from harness.ports.clock import FakeClock
from harness.runner.job_types import JobConfig

data_dir, port, key, mode = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4]
remove_pid = sys.argv[5] if len(sys.argv) > 5 else ""
data_dir.mkdir(parents=True, exist_ok=True)
shop_data = SHOP.model_dump()
shop_data["abilities"].append({
    "id": "demo.shop.send",
    "description": "Send shopping list to shop.",
    "about": "home",
    "effect": "changes",
    "leaves": "yes",
    "undo": "no",
    "action": "tool.call",
    "connection": "demo",
    "tool": "send",
    "receiver": "demo shop",
})
shop_item = Item.model_validate(shop_data)
engine, tools = FakeEngine(), FakeTools()
tools.replies[("demo", "find")] = "Rs 120"
tools.replies[("demo", "send")] = "sent"
if mode == "boot":
    engine.script = [
        [(FIND, "soap")],
        [(FIND, "coffee")],
        "Soap is Rs 120.",
        "Coffee is Rs 250.",
        "Okay.",
        "Okay.",
        "Normal reply EN.",
        "Normal reply HI.",
        "Normal reply MR.",
        "Normal reply book quote.",
        "Normal reply negation.",
        "Normal reply alarm battery.",
        "Normal reply no gas leak.",
        "Normal reply HI heard.",
        [(FIND, "tea"), ("homie.lists.read", "")],
        "Tea is Rs 80 and list read.",
        [(FIND, "tea"), ("homie.lists.read", ""), ("demo.shop.send", "milk")],
        "Sent.",
    ]
else:
    engine.script = [[(FIND, "soap")], "Soap is Rs 120."]
reviewed = {("demo", "find"): "looks", ("demo", "send"): "changes"}
links = EngineLinks(engine=engine, tools=tools, reviewed_tools=reviewed)
rt = HomieRuntime(
    Settings(
        host="127.0.0.1", port=port, data_dir=data_dir, master_key=key,
        bootstrap_home="home-a", named_homes=("home-b",),
        engine=EngineSettings(kind="fake", config=JobConfig()),
    ),
    clock=FakeClock(1798718400.0),
    links=links,
)
rt.make_trial()
if mode == "boot":
    lists = Item.model_validate_json((Path.cwd() / "items/skills/lists/item.json").read_text())
    em = Item.model_validate_json((Path.cwd() / "items/skills/emergency/item.json").read_text())
    for home in ("home-a", "home-b"):
        for it in (lists, em, shop_item):
            rt.registry.install(home, it)
            rt.registry.switch_on(home, it.id)
elif remove_pid:
    rt.front_door.remove("home-a", remove_pid)
c_fridge = rt.front_door.issue_code("home-a")
c_counter = rt.front_door.issue_code("home-a")
c_admin = rt.front_door.issue_code("home-a", approver=True)
c_member = rt.front_door.issue_code("home-a", member="mira")
c_other = rt.front_door.issue_code("home-b")
print(f"CODES {c_fridge} {c_counter} {c_admin} {c_member} {c_other}", flush=True)
web.run_app(rt.web_app(), host="127.0.0.1", port=port, print=None)
"""


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_health(base: str) -> None:
    deadline = time.monotonic() + _HEALTH_TIMEOUT_S

    async def _probe() -> bool:
        async with aiohttp.ClientSession() as s, s.get(f"{base}/health") as resp:
            return resp.status == _HTTP_OK

    while time.monotonic() < deadline:
        try:
            if asyncio.run(_probe()):
                return
        except OSError:
            pass
        time.sleep(0.05)
    raise AssertionError(f"server at {base} did not become healthy")


def _start_server(
    data_dir: Path, port: int, mode: str, *, remove_pid: str = ""
) -> tuple[subprocess.Popen[str], list[str]]:
    cmd = [sys.executable, "-c", _SERVER_SCRIPT, str(data_dir), str(port), MASTER, mode]
    if remove_pid:
        cmd.append(remove_pid)
    proc = subprocess.Popen(
        cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    assert proc.stdout is not None
    line = proc.stdout.readline().strip()
    assert line.startswith("CODES "), f"unexpected startup stdout: {line}"
    _wait_health(f"http://127.0.0.1:{port}")
    return proc, line.split()[1:]


def _launch_browser(pw: Playwright) -> Browser:
    try:
        return pw.chromium.launch(headless=True)
    except PlaywrightError:
        return pw.chromium.launch(headless=True, channel="chrome")


async def _pair(base: str, code: str, label: str, parts: list[str]) -> tuple[int, str, str]:
    payload = Pair(format="homie.pair/1", code=code, label=label, parts=parts).model_dump()
    async with aiohttp.ClientSession() as s, s.post(f"{base}/pair", json=payload) as resp:
        data = await resp.json()
        return resp.status, str(data.get("patch_id", "")), str(data.get("token", ""))


async def _ask(base: str, token: str, req_id: str, text: str, *, conv: str = "") -> Answer:
    headers = {"Authorization": f"Bearer {token}"}
    hello = Hello(format="homie.hello/1", working_parts=["mic", "speaker"]).model_dump_json()
    req = Request(
        format="homie.request/1",
        request_id=req_id,
        conversation_id=conv,
        text=text,
        language="en",
        held=True,
    ).model_dump_json()
    async with (
        aiohttp.ClientSession() as s,
        s.ws_connect(f"{base}/ws", headers=headers) as ws,
    ):
        await ws.send_str(hello)
        await ws.send_str(req)
        msg = await ws.receive_json(timeout=5.0)
        return Answer.model_validate(msg)


def _phone_verify_r1_r4_r6(base: str, admin_code: str, member_code: str) -> None:
    """Verify R1 patch name, R3 grant, R4 two private cards + Done/Sign Out, R6 admin UI."""
    with sync_playwright() as pw:
        browser = _launch_browser(pw)
        try:
            admin_page = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
            member_page = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
            admin_page.goto(f"{base}/")
            admin_page.fill("#pair-code", admin_code)
            admin_page.click("#pair-btn")
            admin_page.locator("#approvals-list .patch-name").get_by_text("Fridge").wait_for(
                timeout=5000
            )
            admin_page.locator("#approvals-list .patch-name").get_by_text("Counter").wait_for(
                timeout=5000
            )
            admin_page.locator("#emergency-setting-wrap").wait_for(state="visible", timeout=5000)
            admin_page.select_option("#setting-scope", "family")
            admin_page.select_option("#setting-lang", "hi")
            admin_page.fill("#setting-emergency", "112")
            admin_page.click("#setting-save-btn")
            admin_page.locator("#settings-list").get_by_text("112").wait_for(timeout=5000)

            member_page.goto(f"{base}/")
            member_page.fill("#pair-code", member_code)
            member_page.click("#pair-btn")
            member_page.locator("#settings-list").get_by_text("112").wait_for(timeout=5000)
            assert member_page.locator("#emergency-setting-wrap").is_hidden()

            # Approve both real pending cards -> two real private answers, no synthetic banner.
            fridge_card = admin_page.locator("#approvals-list .card", has_text="Fridge")
            fridge_card.locator("input[type='checkbox']").check()
            fridge_card.locator("button[data-action='yes_always']").click()
            admin_page.locator("#private-answers-list .private-answer").get_by_text(
                "Soap is Rs 120."
            ).wait_for(timeout=5000)
            admin_page.locator("#grants-list .patch-name").get_by_text("Fridge").wait_for(
                timeout=5000
            )
            fridge_card.wait_for(state="hidden", timeout=5000)
            counter_card = admin_page.locator("#approvals-list .card", has_text="Counter")
            counter_card.locator("input[type='checkbox']").check()
            counter_card.locator("button[data-action='yes_once']").click()
            admin_page.locator("#private-answers-list .private-answer").get_by_text(
                "Coffee is Rs 250."
            ).wait_for(timeout=5000)
            assert member_page.locator("#private-answers-list .private-answer").count() == 0

            cards = admin_page.locator("#private-answers-list .private-answer")
            assert cards.count() == _TWO_CARDS
            # Dismiss the newest card immediately (no later status event) and check whole page.
            cards.nth(1).locator("button[data-action='dismiss_private']").click()
            assert cards.count() == 1
            body_text = admin_page.locator("body").inner_text()
            assert "Coffee is Rs 250." not in body_text
            assert "Soap is Rs 120." in body_text
            admin_page.click("#sign-out-btn")
            assert cards.count() == 0
        finally:
            browser.close()


def _verify_r5_r6_r7(base: str, tok_fridge: str, tok_counter: str, tok_other: str) -> None:
    """Verify 023 speaker language (nothing remembered), R6 EN/HI/MR + quotes, R7 read vs send."""
    assert asyncio.run(_ask(base, tok_fridge, "l1", "दूध संपले", conv="c1")).language == "mr"
    assert asyncio.run(_ask(base, tok_fridge, "l2", "milk is over", conv="c1")).language == "en"
    assert asyncio.run(_ask(base, tok_fridge, "l3", "Speak in Marathi", conv="c2")).language == "en"
    assert asyncio.run(_ask(base, tok_fridge, "l4", "tea is over", conv="c2")).language == "en"
    assert asyncio.run(_ask(base, tok_counter, "l4b", "show the list", conv="c2")).language == "en"
    assert asyncio.run(_ask(base, tok_fridge, "l5", "ok", conv="c3")).language == "en"

    for req_id, text, expected_lang in (
        ("em1", "There is a fire, what do I do?", "en"),
        ("em1b", "There is a fire and no one can get out", "en"),
        ("em1c", "Help, there is a fire and I don\u2019t know if anyone is inside", "en"),
        ("em1d", "There is a gas leak and the alarm is going off", "en"),
        ("em2", "रसोई में आग लग गई", "hi"),
        ("em2b", "आग लगी है और कोई निकल नहीं पा रहा है", "hi"),
        ("em3", "आग लागली, फोन लाव", "mr"),
    ):
        t0 = time.monotonic()
        em = asyncio.run(_ask(base, tok_fridge, req_id, text))
        assert time.monotonic() - t0 < _ONE_SECOND
        assert ("112" in em.spoken, em.language) == (True, expected_lang)
    for idx, quoted in enumerate(
        (
            "The news said there was a fire",
            "'आग लग गई' वाला गाना चलाओ",
            "आग लागली हे गाणे लाव",
            "The book says “the kitchen is on fire”",
            "There is no medical emergency",
            "I replaced the burglar alarm battery",
            "There isn\u2019t a gas leak",
            "मैंने सुना कि आग लग गई",
        )
    ):
        ans = asyncio.run(_ask(base, tok_fridge, f"qt-{idx}", quoted))
        assert "112" not in ans.spoken
        assert "emergency" not in ans.spoken.lower()
    e_other = asyncio.run(_ask(base, tok_other, "em-b", "Fire in the kitchen"))
    assert e_other.spoken == "Call your local emergency number now."

    # R7: After outside text, shared list read runs unasked; subsequent external send STILL asks.
    r7_read = asyncio.run(_ask(base, tok_fridge, "r7-1", "price of tea and read my list"))
    assert r7_read.status == "done"
    assert not r7_read.waiting
    r7_send = asyncio.run(_ask(base, tok_fridge, "r7-2", "price of tea read list and send"))
    assert r7_send.waiting is True


def test_jrn_019_clear_answers_approvals_languages_and_emergency_across_restart(
    tmp_path: Path,
) -> None:
    """019 T07: Live SQLCipher server + two patches + two phones + two homes cover R1-R7."""
    data_dir = tmp_path / "data"
    port1 = _free_port()
    base1 = f"http://127.0.0.1:{port1}"
    proc1, codes = _start_server(data_dir, port1, "boot")
    try:
        c_fridge, c_counter, c_admin, c_member, c_other = codes
        st1, pid_fridge, tok_fridge = asyncio.run(
            _pair(base1, c_fridge, "Fridge", ["mic", "speaker"])
        )
        assert st1 == _HTTP_OK
        st_dup, _, _ = asyncio.run(_pair(base1, c_counter, " fridge ", ["mic", "speaker"]))
        assert st_dup == _HTTP_CONFLICT
        st2, _, tok_counter = asyncio.run(_pair(base1, c_counter, "Counter", ["mic", "speaker"]))
        assert st2 == _HTTP_OK
        st_other, _, tok_other = asyncio.run(_pair(base1, c_other, "Fridge", ["mic", "speaker"]))
        assert st_other == _HTTP_OK

        assert asyncio.run(_ask(base1, tok_fridge, "r-soap", "price of soap")).waiting
        assert asyncio.run(_ask(base1, tok_counter, "r-coffee", "price of coffee")).waiting
        _phone_verify_r1_r4_r6(base1, c_admin, c_member)
        _verify_r5_r6_r7(base1, tok_fridge, tok_counter, tok_other)
    finally:
        proc1.terminate()
        proc1.wait(timeout=5)

    # Restart + R3 revoke Fridge: re-paired Fridge starts with zero grants and must ask again.
    port2 = _free_port()
    base2 = f"http://127.0.0.1:{port2}"
    proc2, codes2 = _start_server(data_dir, port2, "restart", remove_pid=pid_fridge)
    try:
        st_re, _, tok_re = asyncio.run(_pair(base2, codes2[0], "Fridge", ["mic", "speaker"]))
        assert st_re == _HTTP_OK
        assert asyncio.run(_ask(base2, tok_re, "em-after", "Fire in the kitchen")).spoken == (
            "Call 112 now."
        )
        assert asyncio.run(_ask(base2, tok_re, "r-after", "price of soap")).waiting is True
    finally:
        proc2.terminate()
        proc2.wait(timeout=5)

"""End-to-end two-home Memory HTTP, Chromium phone, SQLCipher restart & idle expiry (008 T07)."""

import asyncio
import http.client
import socket
import subprocess
import sys
import time
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import aiohttp
from playwright.sync_api import Browser, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from contracts.generated.homie_pair_1 import Pair

ROOT = Path(__file__).resolve().parent.parent.parent
MASTER = "journey-memory-008-sqlcipher-master-key"
HTTP_OK, HTTP_FORBIDDEN, HTTP_NOT_FOUND = 200, 403, 404

_SERVER_SCRIPT = """
import sys
from pathlib import Path
from aiohttp import web
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.ports.clock import FakeClock

data_dir, port, key, mode, clock_s = (
    Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3], sys.argv[4], float(sys.argv[5])
)
data_dir.mkdir(exist_ok=True)
settings = Settings(
    host="127.0.0.1", port=port, data_dir=data_dir, master_key=key,
    bootstrap_home="home-alpha", named_homes=("home-alpha", "home-beta"),
)
rt = HomieRuntime(settings, clock=FakeClock(clock_s))
if mode == "boot":
    item = Item.model_validate_json((Path.cwd() / "items/skills/lists/item.json").read_text())
    for hid in ("home-alpha", "home-beta"):
        rt.registry.install(hid, item)
        rt.registry.switch_on(hid, item.id)
    kp = rt.front_door.issue_code("home-alpha")
    kitchen = rt.front_door.pair(
        Pair(format="homie.pair/1", code=kp, label="kitchen", parts=["mic", "speaker"]),
        source="127.0.0.1",
    )
    c_admin_a = rt.front_door.issue_code("home-alpha", approver=True)
    c_ravi_a = rt.front_door.issue_code("home-alpha", member="ravi")
    c_admin_b = rt.front_door.issue_code("home-beta", approver=True)
    print(f"READY {kitchen.patch_id} {c_admin_a} {c_ravi_a} {c_admin_b}", flush=True)
else:
    c_admin_a2 = rt.front_door.issue_code("home-alpha", approver=True)
    print(f"READY {c_admin_a2}", flush=True)
web.run_app(rt.web_app(), host="127.0.0.1", port=port, print=None)
"""

_IDLE_EXPIRY_SCRIPT = """
import asyncio
import sys
from pathlib import Path
from aiohttp import web
from contracts.generated.homie_pair_1 import Pair
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.ports.clock import FakeClock
from harness.records.memory import TalkTurn

async def main() -> None:
    db, key = Path(sys.argv[1]), sys.argv[2]
    db.mkdir(exist_ok=True)
    clock = FakeClock(1_700_000_000.0)
    settings = Settings(
        host="127.0.0.1", port=0, data_dir=db, master_key=key,
        bootstrap_home="home-alpha", named_homes=("home-alpha", "home-beta"),
    )
    rt = HomieRuntime(settings, clock=clock)
    kp = rt.front_door.issue_code("home-alpha")
    kitchen = rt.front_door.pair(
        Pair(format="homie.pair/1", code=kp, label="kitchen", parts=["mic", "speaker"]),
        source="127.0.0.1",
    )
    rt.memory.set_retention("home-alpha", kitchen.patch_id, "1d")
    rt.memory.append_talk(
        "home-alpha", kitchen.patch_id, "shared", TalkTurn("user", "old idle phrase", 1_700_000_000)
    )
    talk_key = f"{kitchen.patch_id}|shared"
    raw_before = rt._store.get_kv("home-alpha", "recent_talk", talk_key, deadline_s=1.0)
    assert raw_before is not None and "old idle phrase" in raw_before
    runner = web.AppRunner(rt.web_app())
    await runner.setup()
    try:
        # Advance >24h with ZERO connected WebSockets, ZERO reads, and NO restart.
        clock.advance(86_405.0)
        for _ in range(40):
            await asyncio.sleep(0.05)
            if rt._store.get_kv("home-alpha", "recent_talk", talk_key, deadline_s=1.0) is None:
                break
        assert rt._store.get_kv("home-alpha", "recent_talk", talk_key, deadline_s=1.0) is None
    finally:
        await runner.cleanup()
    print("IDLE_EXPIRY_OK", flush=True)

asyncio.run(main())
"""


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
            if conn.getresponse().status == HTTP_OK:
                conn.close()
                return
            conn.close()
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("server did not become healthy")


@contextmanager
def _server(data_dir: Path, mode: str, clock_s: float) -> Generator[tuple[str, list[str]]]:
    port = _free_port()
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
    proc = subprocess.Popen(
        cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
    )
    try:
        assert proc.stdout is not None
        tokens = proc.stdout.readline().strip().split()[1:]
        _wait_ready(port)
        yield f"http://127.0.0.1:{port}", tokens
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def _launch_browser(pw: Playwright) -> Browser:
    try:
        return pw.chromium.launch()
    except PlaywrightError:
        return pw.chromium.launch(channel="chrome")


async def _pair_http(url: str, code: str, label: str) -> str:
    msg = Pair(format="homie.pair/1", code=code, label=label, parts=["screen"])
    async with (
        aiohttp.ClientSession() as session,
        session.post(f"{url}/pair", json=msg.model_dump()) as resp,
    ):
        assert resp.status == HTTP_OK
        return str((await resp.json())["token"])


async def _exercise_two_home_api(url: str, kitchen_id: str, codes: tuple[str, str, str]) -> None:
    c_admin_a, c_ravi_a, c_admin_b = codes
    tok_a = await _pair_http(url, c_admin_a, "admin-a")
    tok_r = await _pair_http(url, c_ravi_a, "ravi-a")
    tok_b = await _pair_http(url, c_admin_b, "admin-b")
    ha = {"Authorization": f"Bearer {tok_a}"}
    hr = {"Authorization": f"Bearer {tok_r}"}
    hb = {"Authorization": f"Bearer {tok_b}"}
    async with aiohttp.ClientSession() as s:
        async with s.post(
            f"{url}/memory/suggestions",
            headers=ha,
            json={
                "text": "Likes oat milk from recipe",
                "owner_scope": "shared",
                "owners": ["admin"],
                "source_patch_id": kitchen_id,
                "from_outside": True,
            },
        ) as r1:
            sug1 = (await r1.json())["suggestion"]
        async with s.post(
            f"{url}/memory/suggestions",
            headers=ha,
            json={
                "text": "Declined secret phrase",
                "owner_scope": "shared",
                "owners": ["admin"],
                "source_patch_id": kitchen_id,
                "from_outside": False,
            },
        ) as r2:
            sug2_id = (await r2.json())["suggestion"]["suggestion_id"]
        async with s.post(
            f"{url}/memory/suggestions/{sug2_id}/decide", headers=ha, json={"yes": False}
        ) as dec_no:
            assert dec_no.status == HTTP_OK
        async with s.post(
            f"{url}/memory/suggestions/{sug1['suggestion_id']}/decide",
            headers=ha,
            json={"yes": True},
        ) as dec_yes:
            fact_id = str((await dec_yes.json())["fact"]["fact_id"])

        async with s.get(f"{url}/facts", headers=ha) as fa:
            assert len((await fa.json())["facts"]) == 1
        async with s.get(f"{url}/facts", headers=hr) as fr:
            assert (await fr.json())["facts"] == []
        async with s.get(f"{url}/facts", headers=hb) as fb:
            assert (await fb.json())["facts"] == []
        async with s.delete(f"{url}/facts/{fact_id}", headers=hr) as dr:
            assert dr.status == HTTP_NOT_FOUND
        async with s.delete(f"{url}/facts/{fact_id}", headers=ha) as da:
            assert da.status == HTTP_OK


def test_jrn_008_two_home_sqlcipher_restart_idle_expiry_and_phone_page(tmp_path: Path) -> None:
    """008 R1..R8: two-home HTTP + Chromium phone + SQLCipher restart + live idle expiry."""
    db_dir = tmp_path / "sqlcipher-db"
    with _server(db_dir, "boot", 1_700_000_000.0) as (url, tokens):
        kitchen_id, c_admin_a, c_ravi_a, c_admin_b = tokens
        asyncio.run(_exercise_two_home_api(url, kitchen_id, (c_admin_a, c_ravi_a, c_admin_b)))

    with _server(db_dir, "restart", 1_700_086_405.0) as (url2, tokens2):
        (c_admin_a2,) = tokens2
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            page = browser.new_page()
            page.goto(url2)
            page.fill("#pair-code", c_admin_a2)
            page.click("#pair-btn")
            page.wait_for_selector("#memory-section:not([hidden])")
            assert "Likes oat milk" not in page.inner_text("#memory-facts-list")
            browser.close()

    # Live idle >24h expiry verified directly in raw SQLCipher store with zero peers/reads/restart.
    idle = subprocess.run(
        [sys.executable, "-c", _IDLE_EXPIRY_SCRIPT, str(tmp_path / "idle-db"), MASTER],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert idle.returncode == 0, idle.stderr
    assert "IDLE_EXPIRY_OK" in idle.stdout

    log_dump = "".join(p.read_text(encoding="utf-8") for p in db_dir.glob("logs/*"))
    assert "oat milk" not in log_dump
    assert "Declined secret phrase" not in log_dump
    assert "old idle phrase" not in log_dump

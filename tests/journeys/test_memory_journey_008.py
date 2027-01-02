"""End-to-end two-home Memory & R9 Export Consent journey across SQLCipher restart (008 T07)."""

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
from harness.records.memory import TalkTurn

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
    rt.memory.set_retention("home-alpha", kitchen.patch_id, "1d")
    rt.memory.append_talk(
        "home-alpha", kitchen.patch_id, "shared", TalkTurn("user", "old idle phrase", int(clock_s))
    )
    c_admin_a = rt.front_door.issue_code("home-alpha", approver=True)
    c_ravi_a = rt.front_door.issue_code("home-alpha", member="ravi")
    c_admin_b = rt.front_door.issue_code("home-beta", approver=True)
    print(f"READY {kitchen.patch_id} {c_admin_a} {c_ravi_a} {c_admin_b}", flush=True)
else:
    c_admin_a2 = rt.front_door.issue_code("home-alpha", approver=True)
    talk_left = len(rt.memory.recent_talk("home-alpha", sys.argv[6], "shared"))
    print(f"READY {c_admin_a2} {talk_left}", flush=True)
web.run_app(rt.web_app(), host="127.0.0.1", port=port, print=None)
"""

_ENGINE_PROBE_SCRIPT = """
import sys
from pathlib import Path
from contracts.generated.homie_fact_1 import Fact
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from google.adk.models import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field
from harness.adapters.adk.engine import AdkEngine
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.app.wiring import EngineLinks
from harness.gate.memory_export import ExportCheck, ExportGrant, check_memory_export
from harness.ports.clock import FakeClock
from harness.ports.engine import FakeEngine, Goal, MemoryContext, Offer, Outcome
from harness.records.export_grants import StoredExportGrant
from harness.runner.job_types import JobConfig, JobRequest, ReplyOptions

USAGE = types.GenerateContentResponseUsageMetadata(
    prompt_token_count=7, candidates_token_count=2, thoughts_token_count=1
)

class _Rec(BaseLlm):
    model: str = "rec"
    turns: int = 0
    inst: list[str] = Field(default_factory=list[str])
    cont: list[str] = Field(default_factory=list[str])
    async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False):
        del stream
        self.turns += 1
        self.inst.append(llm_request.config.model_dump_json(include={"system_instruction"}))
        self.cont.append(str(llm_request.contents))
        if self.turns == 1 and llm_request.tools_dict:
            name = next(iter(llm_request.tools_dict))
            parts = [
                types.Part(text="Allergic to peanuts thought", thought=True),
                types.Part(function_call=types.FunctionCall(name=name, args={"value": "oat"})),
            ]
        else:
            parts = [types.Part(text="Done.")]
        yield LlmResponse(content=types.Content(role="model", parts=parts), usage_metadata=USAGE)

db, key = Path(sys.argv[1]), sys.argv[2]
db.mkdir(exist_ok=True)
clock = FakeClock(1700000000.0)

def boot(kind, eng):
    s = Settings(
        host="127.0.0.1", port=0, data_dir=db, master_key=key,
        bootstrap_home="home-a", named_homes=("home-a", "home-b"),
        engine=EngineSettings(kind=kind, model="m", config=JobConfig()),
    )
    rt = HomieRuntime(s, clock=clock, links=EngineLinks(engine=eng))
    item = Item.model_validate_json((Path.cwd() / "items/skills/lists/item.json").read_text())
    for h in ("home-a", "home-b"):
        if rt.registry.find(h, item.id) is None:
            rt.registry.install(h, item)
            rt.registry.switch_on(h, item.id)
    return rt

eng = FakeEngine()
rt = boot("local", eng)
def pair(h, lbl, member=""):
    c = rt.front_door.issue_code(h, member=member) if member else rt.front_door.issue_code(h)
    return rt.front_door.pair(
        Pair(format="homie.pair/1", code=c, label=lbl, parts=["mic", "speaker"]), source="127.0.0.1"
    ).patch_id
k, b = pair("home-a", "kitchen"), pair("home-a", "bedroom")
pair("home-a", "asha-p", member="asha")
pair("home-a", "ravi-p", member="ravi")
rt.front_door.set_ownership("home-a", k, ["asha", "ravi"], personal=False)
rt.front_door.set_ownership("home-a", b, ["asha", "ravi"], personal=False)
rt.memory.save_fact("home-a", Fact(
    format="homie.fact/1", fact_id="f1", owner_scope="shared", owners=["asha", "ravi"],
    text="Allergic to peanuts", created_at=1700000000, source_patch_id=k, from_outside=False,
))
eng.script = ["Ok", "Ok", "Ok", "Ok"]
rt.desk.jobs.start(JobRequest("home-a", k, ("speaker",), "r1", "en", "We are out of oat milk"))
clock.advance(60.0)
rt.desk.jobs.start(JobRequest("home-a", k, ("speaker",), "r2", "en", "Add two of those"))
assert "We are out of oat milk" in eng.call_memories[1].recent_talk
assert eng.call_memories[1].facts == ("Allergic to peanuts",)
clock.advance(660.0)
rt.desk.jobs.start(JobRequest("home-a", k, ("speaker",), "r3", "en", "Add two of those"))
assert eng.call_memories[2].recent_talk == ()
rt.desk.jobs.start(JobRequest("home-a", b, ("speaker",), "r4", "en", "Hello"))
assert eng.call_memories[3].facts == ()

# claim_then_return_to_shared
rt.front_door.set_ownership("home-a", k, ["asha"], personal=True)
eng.script = ["Ok", "Ok"]
rt.desk.jobs.start(JobRequest("home-a", k, ("speaker",), "r5", "en", "Private medical note"))
rt.front_door.set_ownership("home-a", k, ["asha", "ravi"], personal=False)
rt.desk.jobs.start(JobRequest("home-a", k, ("speaker",), "r6", "en", "Shared check"))
assert "Private medical note" not in eng.call_memories[5].recent_talk

# R9: remember_without_export + revoke_during_wait + A->B->A across SQLCipher restart
e2 = FakeEngine()
rt2 = boot("gemini", e2)
e2.script = ["Ok", [("homie.lists.clear", "")]]
rt2.desk.jobs.start(JobRequest("home-a", k, ("speaker",), "g1", "en", "Check"))
assert e2.call_memories[0].facts == ()
rt2.export_grants.save_grant(
    StoredExportGrant("eg-w", "home-a", "facts", "shared", "shared", "gemini", "admin", 10, 0)
)
w = rt2.desk.jobs.start(JobRequest("home-a", k, ("mic", "speaker", "screen"), "g2", "en", "Clear"))
assert w.status == "waiting" and e2.call_memories[1].facts == ("Allergic to peanuts",)
rt2.export_grants.revoke_grant("home-a", "eg-w")
e3 = FakeEngine()
rt3 = boot("gemini", e3)
e3.script = ["Cleared"]
rt3.desk.jobs.answer("home-a", w.approval_id, yes=True, reply=ReplyOptions(person="asha"))
assert e3.call_memories[0].facts == ()
rt3.export_grants.save_grant(
    StoredExportGrant("eg-s", "home-a", "facts", "shared", "shared", "gemini", "admin", 10, 0)
)
boot("openai", FakeEngine())
e4 = FakeEngine()
rt4 = boot("gemini", e4)
e4.script = ["Ok"]
rt4.desk.jobs.start(JobRequest("home-a", k, ("speaker",), "g3", "en", "After switch"))
assert e4.call_memories[0].facts == ()

# Mid-burst revocation with AdkEngine + recording provider
rec = _Rec()
rt4.export_grants.save_grant(
    StoredExportGrant("eg-m", "home-a", "facts", "shared", "shared", "gemini", "admin", 10, 0)
)
def sup():
    gs = tuple(ExportGrant(g.grant_id, g.home_id, g.data_class, g.owner_scope, g.owner,
        g.provider_receiver, g.granted_by, g.granted_at, g.ends_at, g.stopped)
        for g in rt4.export_grants.list_grants("home-a"))
    now_s = int(clock.now(deadline_s=1))
    req = ExportCheck("home-a", "facts", "shared", "shared", "gemini", now_s)
    ok = check_memory_export(req, gs)
    return MemoryContext(facts=("Allergic to peanuts",) if ok else ())
def perf(_a, _v):
    rt4.export_grants.revoke_grant("home-a", "eg-m")
    return Outcome("done", "ok")
g_mid = Goal("Add", "en", (Offer("lists.add", "add"),), memory_for_call=sup)
AdkEngine(lambda: rec).burst(g_mid, perf, max_rounds=6, deadline_s=5)
assert "Allergic to peanuts" in rec.inst[0]
assert "Allergic to peanuts" not in rec.inst[1]
assert "Allergic to peanuts" not in rec.cont[1]
print("ENGINE_JOURNEY_OK", flush=True)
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
def _server(
    data_dir: Path, mode: str, clock_s: float, extra: str = ""
) -> Generator[tuple[str, list[str]]]:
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
    if extra:
        cmd.append(extra)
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
    ha, hr, hb = (
        {"Authorization": f"Bearer {tok_a}"},
        {"Authorization": f"Bearer {tok_r}"},
        {"Authorization": f"Bearer {tok_b}"},
    )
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
    """008 R1..R8: two-home HTTP + Chromium phone screen + SQLCipher restart + idle expiry."""
    db_dir = tmp_path / "sqlcipher-db"
    with _server(db_dir, "boot", 1_700_000_000.0) as (url, tokens):
        kitchen_id, c_admin_a, c_ravi_a, c_admin_b = tokens
        asyncio.run(_exercise_two_home_api(url, kitchen_id, (c_admin_a, c_ravi_a, c_admin_b)))

    # Restart >24h later on real SQLCipher: idle 1d talk auto-purged, deleted fact stays gone.
    with _server(db_dir, "restart", 1_700_086_405.0, extra=kitchen_id) as (url2, tokens2):
        c_admin_a2, talk_left = tokens2
        assert talk_left == "0"
        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            page = browser.new_page()
            page.goto(url2)
            page.fill("#pair-code", c_admin_a2)
            page.click("#pair-btn")
            page.wait_for_selector("#memory-section:not([hidden])")
            assert "Likes oat milk" not in page.inner_text("#memory-facts-list")
            browser.close()

    log_dump = "".join(p.read_text(encoding="utf-8") for p in db_dir.glob("logs/*"))
    assert "oat milk" not in log_dump
    assert "Declined secret phrase" not in log_dump
    assert "old idle phrase" not in log_dump


def test_jrn_008_engine_memory_and_r9_export_consent_across_sqlcipher_restart(
    tmp_path: Path,
) -> None:
    """008 R1/R4/R6/R9: 1m vs 11m talk, two-patch, claim-return, A->B->A, wait & mid-burst."""
    proc = subprocess.run(
        [sys.executable, "-c", _ENGINE_PROBE_SCRIPT, str(tmp_path / "eng-db"), MASTER],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert "ENGINE_JOURNEY_OK" in proc.stdout

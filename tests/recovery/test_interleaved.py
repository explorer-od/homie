"""Two differently set up homes, writes interleaved, a power cut and a cold start (RVY-1).

Home-alpha talks English through a fridge patch with a screen; home-beta talks Hindi through
a nightstand patch with a speaker and a screen. Both homes get their item from the owner
commands of the real program. The power goes inside alpha's third write, while beta holds an
acknowledged change that undo can still take back. After a cold start each home is checked on
its own: exact lists, the receipts its answers showed, its log lines and their outcomes, and
that its patch key still works. A delayed retry of an older request after a newer write must
not move undo onto the older entry.
"""

import asyncio
import json
import socket
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import aiohttp

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

ROOT = Path(__file__).resolve().parent.parent.parent
LISTS_MANIFEST = ROOT / "items" / "skills" / "lists" / "item.json"
LISTS_ID = "homie.lists"
HTTP_OK = 200
POWER_CUT = 86
CUT_VALUE = "Detergent"


@dataclass(frozen=True)
class Home:
    """One home's setup: its patch, its language and the words it uses."""

    home_id: str
    label: str
    parts: tuple[str, ...]
    language: str
    add: str
    show: str
    undo: str
    added: str


ALPHA = Home(
    "home-alpha",
    "Fridge",
    ("mic", "screen"),
    "en",
    "{x} is over",
    "show list",
    "undo",
    "Added {x} to the list.",
)
BETA = Home(
    "home-beta",
    "Nightstand",
    ("mic", "speaker", "screen"),
    "hi",
    "{x} खत्म हो गया",
    "सूची दिखाओ",
    "वापस लो",
    "{x} सूची में जोड़ दिया.",
)

# The first boot wraps the real store so that the power goes inside one write: after the entry
# row of CUT_VALUE, before its log row and the commit. Nothing is installed here; the owner
# commands did that before this boot.
FIRST_BOOT_WITH_CUT = """
import json, os, sys
from pathlib import Path
from aiohttp import web
from harness.adapters.sqlcipher import store as sqlcipher_store
from harness.app.runtime import HomieRuntime
from harness.app.settings import load_settings

ready, cut_value, *homes = sys.argv[1:]
settings = load_settings(os.environ)
real = sqlcipher_store.SqlCipherStore(settings.data_dir, settings.master_key)


def _power_cut(*_args):
    os._exit(86)


class CutStore:
    def __getattr__(self, name):
        return getattr(real, name)

    def append_entry(self, home_id, request, *, deadline_s):
        if request.value == cut_value:
            sqlcipher_store.insert_event = _power_cut
        return real.append_entry(home_id, request, deadline_s=deadline_s)


rt = HomieRuntime(settings, store=CutStore())
Path(ready).write_text(json.dumps({h: rt.front_door.issue_code(h) for h in homes}))
web.run_app(rt.web_app(), host=settings.host, port=settings.port, print=None)
"""
# Read back after the server stopped: each home's entries with receipts, and its log lines
# with the outcome each one recorded.
READ_STORE = """
import json, os, sys
from harness.app.runtime import HomieRuntime
from harness.app.settings import load_settings

rt = HomieRuntime(load_settings(os.environ))
out = {}
for home in sys.argv[1:]:
    entries = [[e.value, e.receipt_id] for e in rt.records.read(home, "shopping")]
    events = [
        [e.event_type, e.detail.rsplit("result=", 1)[-1]] for e in rt.records.audit_events(home)
    ]
    out[home] = {"entries": entries, "events": events}
print(json.dumps(out))
"""


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _env(port: int, data_dir: Path) -> dict[str, str]:
    return {
        "PATH": "",
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(data_dir),
        "HOMIE_MASTER_KEY": "recovery-master-key-0003",
        "HOMIE_MODE": "home",
    }


def _owner(data_dir: Path, *argv: str) -> None:
    """One owner change through the real program, which exits when done."""
    program = [sys.executable, "-m", "harness.app", *argv]
    env = _env(_free_port(), data_dir)
    subprocess.run(program, cwd=ROOT, env=env, check=True, capture_output=True, timeout=30)


async def _wait_health(base_url: str) -> None:
    deadline = time.monotonic() + 10.0
    async with aiohttp.ClientSession() as session:
        while time.monotonic() < deadline:
            try:
                async with session.get(f"{base_url}/health") as resp:
                    if resp.status == HTTP_OK:
                        return
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(0.05)
    raise TimeoutError("server did not become ready")


async def _codes(base_url: str, ready_file: Path) -> dict[str, str]:
    await _wait_health(base_url)
    deadline = time.monotonic() + 10.0
    while not await asyncio.to_thread(ready_file.is_file):
        if time.monotonic() > deadline:
            raise TimeoutError("no pairing codes")
        await asyncio.sleep(0.05)
    text = await asyncio.to_thread(ready_file.read_text, encoding="utf-8")
    codes: dict[str, str] = json.loads(text)
    return codes


def _say(home: Home, text: str, request_id: str) -> str:
    request = Request(
        format="homie.request/1",
        request_id=request_id,
        text=text,
        held=True,
        language=home.language,
    )
    return request.model_dump_json()


def _hello(home: Home) -> str:
    hello = Hello(format="homie.hello/1", working_parts=list(home.parts), language=home.language)
    return hello.model_dump_json()


async def _pair(session: aiohttp.ClientSession, base_url: str, home: Home, code: str) -> str:
    pair = Pair(format="homie.pair/1", code=code, label=home.label, parts=list(home.parts))
    async with session.post(f"{base_url}/pair", json=pair.model_dump()) as resp:
        assert resp.status == HTTP_OK
        creds: dict[str, Any] = await resp.json()
    return str(creds["token"])


Step = tuple[Home, str, str]


async def _talk(base_url: str, tokens: dict[str, str], steps: list[Step]) -> list[Answer | None]:
    """Run the steps in order over one open socket per home; None where the power went."""
    answers: list[Answer | None] = []
    async with aiohttp.ClientSession() as session:
        sockets: dict[str, aiohttp.ClientWebSocketResponse] = {}
        for home in (ALPHA, BETA):
            headers = {"Authorization": f"Bearer {tokens[home.home_id]}"}
            ws = await session.ws_connect(f"{base_url}/ws", headers=headers)
            await ws.send_str(_hello(home))
            sockets[home.home_id] = ws
        for home, text, request_id in steps:
            ws = sockets[home.home_id]
            await ws.send_str(_say(home, text, request_id))
            msg = await ws.receive()
            got = msg.type == aiohttp.WSMsgType.TEXT
            answers.append(Answer.model_validate_json(msg.data) if got else None)
        for ws in sockets.values():
            await ws.close()
    return answers


BEFORE_CUT: list[Step] = [
    (ALPHA, ALPHA.add.format(x="Shampoo"), "a-1"),
    (BETA, BETA.add.format(x="Rice"), "b-1"),
    (ALPHA, ALPHA.add.format(x="Soap"), "a-2"),
    (BETA, BETA.add.format(x="Dal"), "b-2"),
    (ALPHA, ALPHA.add.format(x=CUT_VALUE), "a-3"),
]
AFTER_CUT: list[Step] = [
    (ALPHA, ALPHA.show, "a-4"),
    (BETA, BETA.show, "b-3"),
    # Alpha retries the write the power took, then an older request arrives late.
    (ALPHA, ALPHA.add.format(x=CUT_VALUE), "a-3"),
    (ALPHA, ALPHA.add.format(x="Shampoo"), "a-1"),
    # Beta's older request arrives late after its newer, acknowledged write.
    (BETA, BETA.add.format(x="Rice"), "b-1"),
    (ALPHA, ALPHA.undo, "a-5"),
    (BETA, BETA.undo, "b-4"),
    (ALPHA, ALPHA.show, "a-6"),
    (BETA, BETA.show, "b-5"),
]


async def _first_boot(base_url: str, ready_file: Path) -> tuple[dict[str, str], list[Any]]:
    codes = await _codes(base_url, ready_file)
    async with aiohttp.ClientSession() as session:
        tokens = {
            h.home_id: await _pair(session, base_url, h, codes[h.home_id]) for h in (ALPHA, BETA)
        }
    return tokens, await _talk(base_url, tokens, BEFORE_CUT)


async def _after_restart(base_url: str, tokens: dict[str, str]) -> list[Any]:
    await _wait_health(base_url)
    return await _talk(base_url, tokens, AFTER_CUT)


def _cut_then_cold_start(tmp_path: Path) -> tuple[list[Any], list[Any], dict[str, Any]]:
    data_dir = tmp_path / "data"
    for home in (ALPHA, BETA):
        _owner(data_dir, "--home", home.home_id, "--install", str(LISTS_MANIFEST))
        _owner(data_dir, "--home", home.home_id, "--switch-on", LISTS_ID)
    port1, ready = _free_port(), tmp_path / "ready.json"
    args = [str(ready), CUT_VALUE, ALPHA.home_id, BETA.home_id]
    first = subprocess.Popen(
        [sys.executable, "-c", FIRST_BOOT_WITH_CUT, *args], cwd=ROOT, env=_env(port1, data_dir)
    )
    try:
        tokens, before = asyncio.run(_first_boot(f"http://127.0.0.1:{port1}", ready))
        assert first.wait(timeout=5) == POWER_CUT
    finally:
        first.kill()
        first.wait(timeout=5)
    port2 = _free_port()
    second = subprocess.Popen(
        [sys.executable, "-m", "harness.app"], cwd=ROOT, env=_env(port2, data_dir)
    )
    try:
        after = asyncio.run(_after_restart(f"http://127.0.0.1:{port2}", tokens))
    finally:
        second.terminate()
        second.wait(timeout=5)
    homes = [ALPHA.home_id, BETA.home_id]
    stored = subprocess.run(
        [sys.executable, "-c", READ_STORE, *homes],
        cwd=ROOT,
        env=_env(port2, data_dir),
        capture_output=True,
        check=True,
        text=True,
    )
    return before, after, json.loads(stored.stdout)


def _receipt(answer: Answer | None) -> str:
    assert answer is not None
    assert answer.status == "done"
    assert answer.receipt_id
    return answer.receipt_id


def test_rvy1_interleaved_recovery(tmp_path: Path) -> None:
    before, after, stored = _cut_then_cold_start(tmp_path)
    a1, b1, a2, b2, cut = before
    assert cut is None
    assert b1.spoken == BETA.added.format(x="Rice")
    assert a1.shown == ALPHA.added.format(x="Shampoo")
    a_show, b_show, a_retry, a_late, b_late, a_undo, b_undo, a_end, b_end = after
    # The cut write left nothing; beta's acknowledged writes are all there.
    assert a_show.lines == ["Shampoo", "Soap"]
    assert b_show.lines == ["Rice", "Dal"]
    assert (a_show.shown, b_show.shown) == ("Here is the list.", "यह रही सूची.")
    # Late retries answer with the receipts their first answers showed, and add nothing.
    assert _receipt(a_late) == _receipt(a1)
    assert _receipt(b_late) == _receipt(b1)
    assert _receipt(a_retry) not in {_receipt(a1), _receipt(a2)}
    # Undo takes back each home's newest change, not the request that came late.
    assert a_undo.status == b_undo.status == "done"
    assert a_end.lines == ["Shampoo", "Soap"]
    assert b_end.lines == ["Rice"]
    alpha, beta = stored[ALPHA.home_id], stored[BETA.home_id]
    assert alpha["entries"] == [["Shampoo", _receipt(a1)], ["Soap", _receipt(a2)]]
    assert beta["entries"] == [["Rice", _receipt(b1)]]
    assert _receipt(b2) not in {r for _, r in beta["entries"]}
    add, undo = "collection.add", "collection.undo"
    assert alpha["events"] == [
        [add, "added"],
        [add, "added"],
        [add, "added"],
        [add, "existing"],
        [undo, "removed"],
    ]
    assert beta["events"] == [[add, "added"], [add, "added"], [add, "existing"], [undo, "removed"]]

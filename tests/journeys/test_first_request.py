"""A new patch pairs with the real server and asks before any item is installed (JOU-2)."""

import asyncio
import json
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import aiohttp
import pytest

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

ROOT = Path(__file__).resolve().parent.parent.parent
HTTP_OK = 200
START_TIMEOUT_S = 10.0


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


async def _code_when_ready(base_url: str, proc: subprocess.Popen[str]) -> str:
    """Read the printed pairing code, then wait until the server answers its health check."""
    assert proc.stdout is not None
    code = ""
    while not code:
        line = await asyncio.wait_for(asyncio.to_thread(proc.stdout.readline), START_TIMEOUT_S)
        assert line, "the server stopped before printing its pairing code"
        if line.startswith("PAIRING_CODE "):
            code = dict(part.split("=", 1) for part in line.split()[1:])["code"]
    deadline = time.monotonic() + START_TIMEOUT_S
    async with aiohttp.ClientSession() as session:
        while time.monotonic() < deadline:
            try:
                async with session.get(f"{base_url}/health") as resp:
                    if resp.status == HTTP_OK:
                        return code
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(0.05)
    raise TimeoutError("the server did not start in time")


async def _screen_cycle(ws: aiohttp.ClientWebSocketResponse, request: Request) -> None:
    """Keep the same paired identity while the screen fails and recovers."""
    suffix = secrets.token_hex(4)
    for index, (parts, expected) in enumerate(
        [(["mic", "speaker"], "unsupported"), (["mic", "screen"], "done")]
    ):
        hello = Hello(format="homie.hello/1", working_parts=parts)
        follow = request.model_copy(
            update={"request_id": f"cycle-{index}", "text": request.text + suffix}
        )
        await ws.send_str(hello.model_dump_json())
        await ws.send_str(follow.model_dump_json())
        result = Answer.model_validate_json(await ws.receive_str(timeout=5))
        assert (result.request_id, result.status) == (follow.request_id, expected)
        if expected == "done":
            assert f"Recorded sample{suffix}." in result.shown


async def _journey(
    base_url: str, proc: subprocess.Popen[str], text: str = "milk is over", output: str = "speaker"
) -> tuple[Answer, bool]:
    code = await _code_when_ready(base_url, proc)
    pair = Pair(
        format="homie.pair/1",
        code=code,
        label=f"Hall-{code[-4:]}",
        parts=["mic", "screen", "speaker"],
    )
    hello = Hello(format="homie.hello/1", working_parts=["mic", output])
    request = Request(format="homie.request/1", request_id="hall-1", text=text, held=True)
    async with aiohttp.ClientSession() as session:
        async with session.post(f"{base_url}/pair", json=pair.model_dump()) as resp:
            assert resp.status == HTTP_OK
            body: dict[str, Any] = await resp.json()
        headers = {"Authorization": f"Bearer {body['token']}"}
        async with session.ws_connect(f"{base_url}/ws", headers=headers) as ws:
            await ws.send_str(hello.model_dump_json())
            await ws.send_str(request.model_dump_json())
            answer = Answer.model_validate_json(await ws.receive_str())
            if output == "screen" and answer.status == "done":
                await _screen_cycle(ws, request)
        stranger = {"Authorization": "Bearer made-up-token"}
        try:
            async with session.ws_connect(f"{base_url}/ws", headers=stranger):
                stranger_got_in = True
        except aiohttp.WSServerHandshakeError:
            stranger_got_in = False
    return answer, stranger_got_in


def _start_and_ask(
    tmp_path: Path, manifest: str = "", text: str = "milk is over", output: str = "speaker"
) -> Answer:
    port = _free_port()
    env = {
        "PATH": "",
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(tmp_path / "data"),
        "HOMIE_MASTER_KEY": "journey-master-key-0002",
        "HOMIE_MODE": "home",
    }
    if manifest:
        env["HOMIE_SWITCH_ON"] = manifest
        env["HOMIE_BOOTSTRAP_HOME"] = "home-hall"
    proc = subprocess.Popen(
        [sys.executable, "-m", "harness.app", "--issue-code", "home-hall"],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        answer, stranger_got_in = asyncio.run(
            _journey(f"http://127.0.0.1:{port}", proc, text, output)
        )
    finally:
        proc.terminate()
        proc.wait(timeout=5)
        if proc.stdout is not None:
            proc.stdout.close()
    assert not stranger_got_in
    return answer


def test_jou2_a_new_patch_pairs_and_hears_that_nothing_is_installed_yet(tmp_path: Path) -> None:
    answer = _start_and_ask(tmp_path)
    assert (answer.request_id, answer.status) == ("hall-1", "unsupported")
    assert answer.spoken


def _package(name: str) -> dict[str, Any]:
    source = (ROOT / "items/skills/lists/item.json").read_text()
    data = json.loads(source.replace("homie.lists", f"local.{name}").replace("shopping", name))
    data["needs_parts"] = ["mic", "screen"]
    ability = data["abilities"][0]
    ability["phrases"] = [
        {
            "language": "en",
            "pattern": f"^record {name} (?P<entry>.+)$",
            "reply_done": "Recorded {entry}.",
            "reply_exists": "Present.",
            "reply_failed": "Failed.",
        }
    ]
    data["abilities"] = [ability]
    return dict(data)


@pytest.mark.parametrize("name", ["orchard", "rehearsal"])
@pytest.mark.parametrize("output", ["speaker", "screen"])
def test_jou2_package_follows_live_parts(tmp_path: Path, name: str, output: str) -> None:
    """A renamed collection accepts its new phrase only with the required working output."""
    data = _package(name)
    path = tmp_path / "item.json"
    path.write_text(json.dumps(data))
    text = f"record {name} sample"
    control = _start_and_ask(tmp_path, str(path), "unexpected phrase", "screen")
    assert control.status == "unsupported"
    answer = _start_and_ask(tmp_path, str(path), text, output)
    assert answer.status == ("done" if output == "screen" else "unsupported")
    if output == "screen":
        assert "Recorded sample." in answer.shown
    after_restart = _start_and_ask(tmp_path, str(path), text, "screen")
    expected = "Present." if output == "screen" else "Recorded sample."
    assert after_restart.status == "done"
    assert expected in after_restart.shown


def test_jou2_generated_packages_keep_separate_records_in_either_order(tmp_path: Path) -> None:
    """017 R10: Reversing discovery must preserve the selected collection across restart."""
    names = [f"unit{secrets.token_hex(6)}" for _ in range(2)]
    files: list[str] = []
    for name in names:
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(_package(name)))
        files.append(str(path))
    for order, selected in enumerate((files, files[::-1])):
        folder = tmp_path / f"home-{order}"
        folder.mkdir()
        catalog = ",".join(selected)
        for name in names:
            text = f"record {name} sample"
            first = _start_and_ask(folder, catalog, text, "screen")
            assert (first.status, first.shown) == ("done", "Recorded sample."), name
        retry = _start_and_ask(folder, catalog, f"record {names[0]} sample", "screen")
        assert (retry.status, retry.shown) == ("done", "Present."), names

"""Full end-to-end journey: shampoo from bathroom to fridge across two homes (JOU-1, JOU-2)."""

import asyncio
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import aiohttp

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

ROOT = Path(__file__).resolve().parent.parent.parent
LISTS_MANIFEST = ROOT / "items" / "skills" / "lists" / "item.json"
HTTP_OK = 200

LISTS_ID = "homie.lists"
HOMES = ("home-alpha", "home-beta")
# One pairing code per patch, in the order the journey pairs them.
CODE_FOR = {
    "alpha_bath": "home-alpha",
    "alpha_fridge": "home-alpha",
    "alpha_light": "home-alpha",
    "beta_kitchen": "home-beta",
}
START_TIMEOUT_S = 10.0


def _homie(args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """Run the real `python -m harness.app` command, as the owner would."""
    return subprocess.run(
        [sys.executable, "-m", "harness.app", *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=START_TIMEOUT_S,
        check=False,
    )


def _owner_sets_up(env: dict[str, str]) -> None:
    """The owner installs the lists item in each home, then switches it on (REG-1)."""
    for home in HOMES:
        installed = _homie(["--home", home, "--install", str(LISTS_MANIFEST)], env)
        assert installed.returncode == 0, installed.stderr
        assert f"INSTALLED home={home} item={LISTS_ID} state=off" in installed.stdout
        switched = _homie(["--home", home, "--switch-on", LISTS_ID], env)
        assert switched.returncode == 0, switched.stderr
        assert f"SWITCHED_ON home={home} item={LISTS_ID}" in switched.stdout


def _start_server(env: dict[str, str]) -> subprocess.Popen[str]:
    """Start the real server, asking for one pairing code per patch."""
    args = [arg for home in CODE_FOR.values() for arg in ("--issue-code", home)]
    return subprocess.Popen(
        [sys.executable, "-m", "harness.app", *args],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    )


def _stop_server(proc: subprocess.Popen[str]) -> None:
    proc.terminate()
    proc.wait(timeout=5)
    if proc.stdout is not None:
        proc.stdout.close()


async def _read_codes(proc: subprocess.Popen[str]) -> dict[str, str]:
    """Read the printed pairing codes, in order, from the server's output."""
    assert proc.stdout is not None
    printed: list[tuple[str, str]] = []
    while len(printed) < len(CODE_FOR):
        line = await asyncio.wait_for(asyncio.to_thread(proc.stdout.readline), START_TIMEOUT_S)
        assert line, "harness server stopped before printing its pairing codes"
        if line.startswith("PAIRING_CODE "):
            fields = dict(part.split("=", 1) for part in line.split()[1:])
            printed.append((fields["home"], fields["code"]))
    assert [home for home, _code in printed] == list(CODE_FOR.values())
    return {name: code for name, (_home, code) in zip(CODE_FOR, printed, strict=True)}


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


async def _wait_ready(base_url: str, proc: subprocess.Popen[str]) -> dict[str, str]:
    codes = await _read_codes(proc)
    deadline = time.monotonic() + START_TIMEOUT_S
    async with aiohttp.ClientSession() as session:
        while time.monotonic() < deadline:
            try:
                async with session.get(f"{base_url}/health") as resp:
                    if resp.status == HTTP_OK:
                        return codes
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(0.05)
    raise TimeoutError("harness server did not start in time")


async def _pair(session: aiohttp.ClientSession, base_url: str, msg: Pair) -> tuple[str, str]:
    async with session.post(f"{base_url}/pair", json=msg.model_dump()) as resp:
        assert resp.status == HTTP_OK
        body: dict[str, Any] = await resp.json()
        return str(body["patch_id"]), str(body["token"])


async def _ask(
    session: aiohttp.ClientSession,
    base_url: str,
    token: str,
    hello: Hello,
    req: Request,
) -> Answer:
    headers = {"Authorization": f"Bearer {token}"}
    async with session.ws_connect(f"{base_url}/ws", headers=headers) as ws:
        await ws.send_str(hello.model_dump_json())
        await ws.send_str(req.model_dump_json())
        return Answer.model_validate_json(await ws.receive_str())


async def _verify_beta_home(
    session: aiohttp.ClientSession, base_url: str, creds: dict[str, tuple[str, str]]
) -> None:
    _beta_id, beta_tok = creds["beta_kitchen"]
    beta_hi = Hello(
        format="homie.hello/1",
        working_parts=["mic", "speaker", "screen"],
        language="hi",
    )
    ans_hi = await _ask(
        session,
        base_url,
        beta_tok,
        beta_hi,
        Request(
            format="homie.request/1",
            request_id="b-1",
            text="दूध खत्म हो गया",
            held=True,
            language="hi",
        ),
    )
    assert ans_hi.status == "done"
    assert "दूध" in ans_hi.shown


async def _verify_adds(
    session: aiohttp.ClientSession, base_url: str, creds: dict[str, tuple[str, str]]
) -> None:
    _bath_id, bath_tok = creds["alpha_bath"]
    bath_en = Hello(format="homie.hello/1", working_parts=["mic", "speaker", "light"])
    ans1 = await _ask(
        session,
        base_url,
        bath_tok,
        bath_en,
        Request(format="homie.request/1", request_id="a-1", text="Shampoo is over", held=True),
    )
    assert ans1.status == "done"
    assert "Shampoo" in ans1.spoken
    assert ans1.signal == "ok"

    ans_dup = await _ask(
        session,
        base_url,
        bath_tok,
        bath_en,
        Request(format="homie.request/1", request_id="a-2", text="shampoo is over", held=True),
    )
    assert ans_dup.status == "done"
    assert "already" in ans_dup.spoken.lower()

    bath_mr = Hello(
        format="homie.hello/1",
        working_parts=["mic", "speaker", "light"],
        language="mr",
    )
    ans_mr = await _ask(
        session,
        base_url,
        bath_tok,
        bath_mr,
        Request(
            format="homie.request/1", request_id="a-3", text="साबण संपला", held=True, language="mr"
        ),
    )
    assert ans_mr.status == "done"
    assert "साबण" in ans_mr.spoken
    await _verify_beta_home(session, base_url, creds)


async def _verify_list_and_undo(
    session: aiohttp.ClientSession, base_url: str, creds: dict[str, tuple[str, str]]
) -> None:
    _bath_id, bath_tok = creds["alpha_bath"]
    _fridge_id, fridge_tok = creds["alpha_fridge"]
    _light_id, light_tok = creds["alpha_light"]

    fridge = Hello(format="homie.hello/1", working_parts=["mic", "screen", "light"])
    listed = await _ask(
        session,
        base_url,
        fridge_tok,
        fridge,
        Request(format="homie.request/1", request_id="a-4", text="show list", held=True),
    )
    assert listed.lines == ["Shampoo", "साबण"]
    assert listed.spoken == ""

    light = Hello(format="homie.hello/1", working_parts=["mic", "light"])
    ans_light = await _ask(
        session,
        base_url,
        light_tok,
        light,
        Request(format="homie.request/1", request_id="a-5", text="Paste is over", held=True),
    )
    assert ans_light.status == "done"
    assert ans_light.signal == "ok"
    assert ans_light.spoken == ""
    assert ans_light.shown == ""

    bath_en = Hello(format="homie.hello/1", working_parts=["mic", "speaker", "light"])
    ans_undo = await _ask(
        session,
        base_url,
        bath_tok,
        bath_en,
        Request(format="homie.request/1", request_id="a-6", text="Undo", held=True),
    )
    assert ans_undo.status == "done"
    after_undo = await _ask(
        session,
        base_url,
        fridge_tok,
        fridge,
        Request(format="homie.request/1", request_id="a-7", text="show list", held=True),
    )
    # The bathroom's undo takes back the bathroom's own last new entry, not the light's Paste.
    assert after_undo.lines == ["Shampoo", "Paste"]


async def _verify_two_homes(
    session: aiohttp.ClientSession, base_url: str, creds: dict[str, tuple[str, str]]
) -> None:
    await _verify_adds(session, base_url, creds)
    await _verify_list_and_undo(session, base_url, creds)


async def _run_journey(base_url: str, proc: subprocess.Popen[str]) -> None:
    codes = await _wait_ready(base_url, proc)
    async with aiohttp.ClientSession() as session:
        creds = {
            "alpha_bath": await _pair(
                session,
                base_url,
                Pair(
                    format="homie.pair/1",
                    code=codes["alpha_bath"],
                    label="Bath",
                    parts=["mic", "speaker", "light"],
                ),
            ),
            "alpha_fridge": await _pair(
                session,
                base_url,
                Pair(
                    format="homie.pair/1",
                    code=codes["alpha_fridge"],
                    label="Fridge",
                    parts=["mic", "screen", "light"],
                ),
            ),
            "alpha_light": await _pair(
                session,
                base_url,
                Pair(
                    format="homie.pair/1",
                    code=codes["alpha_light"],
                    label="Light",
                    parts=["mic", "light"],
                ),
            ),
            "beta_kitchen": await _pair(
                session,
                base_url,
                Pair(
                    format="homie.pair/1",
                    code=codes["beta_kitchen"],
                    label="Kitchen",
                    parts=["mic", "speaker", "screen"],
                ),
            ),
        }
        await _verify_two_homes(session, base_url, creds)


def test_jou1_shampoo_from_bathroom_to_fridge_across_two_homes(tmp_path: Path) -> None:
    port = _free_port()
    env = {
        "PATH": "",
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(tmp_path / "data"),
        "HOMIE_MASTER_KEY": "journey-master-key-0001",
        "HOMIE_MODE": "home",
    }
    _owner_sets_up(env)
    proc = _start_server(env)
    try:
        asyncio.run(_run_journey(f"http://127.0.0.1:{port}", proc))
    finally:
        _stop_server(proc)

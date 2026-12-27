"""Requests of two homes, followed in the log of the real server by its own command (JOU-2)."""

import asyncio
import os
import re
import socket
import subprocess
import sys
from pathlib import Path

import aiohttp

from tests.standins.patch import StandInPatch

ROOT = Path(__file__).resolve().parents[2]
LISTS = ROOT / "items/skills/lists/item.json"
TIMEOUT_S = 10.0
SAID = ("Shampoo", "साबण")
WHOLE_WAY = [
    "request.arrived",
    "request.understood",
    "gate.decided",
    "ability.ended",
    "request.answered",
    "answer.sent",
]


def _homie(env: dict[str, str], *args: str) -> str:
    """What the owner sees after a homie command."""
    command = [sys.executable, "-m", "harness.app", *args]
    done = subprocess.run(
        command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=TIMEOUT_S, check=True
    )
    return done.stdout


async def _talk(base_url: str, codes: list[str]) -> None:
    """Two homes ask, one sends its request again, and a stranger tries the door."""
    bathroom, kitchen = StandInPatch("bathroom"), StandInPatch("kitchen", language="mr")
    async with aiohttp.ClientSession() as session:
        for patch, code in zip((bathroom, kitchen), codes, strict=True):
            for _try in range(100):
                try:
                    await patch.pair_http(base_url, code, session=session)
                    break
                except aiohttp.ClientError:  # still starting
                    await asyncio.sleep(0.05)
            patch.hold_talk()
        await bathroom.send_over_ws(base_url, "one", "Shampoo is over", session=session)
        await kitchen.send_over_ws(base_url, "one", "साबण संपला", session=session)
        await bathroom.send_over_ws(base_url, "one", "Shampoo is over", session=session)
        kitchen.token = kitchen.token[::-1]  # a key nobody was given
        try:
            await kitchen.send_over_ws(base_url, "two", "साबण संपला", session=session)
        except aiohttp.WSServerHandshakeError:
            return
        raise AssertionError("a stranger got in")


def test_jou2_each_request_can_be_followed_and_nobodys_words_are_kept(tmp_path: Path) -> None:
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]
    env = {
        "PATH": os.environ["PATH"],
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(tmp_path / "data"),
        "HOMIE_MASTER_KEY": "journey-master-key-0003",
        "HOMIE_SWITCH_ON": str(LISTS),
    }
    homes = ("--issue-code", "home-asha", "--issue-code", "home-ravi")
    server = subprocess.Popen(
        [sys.executable, "-m", "harness.app", *homes],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert server.stdout is not None
        codes = [server.stdout.readline().strip().rpartition("code=")[2] for _ in homes[::2]]
        asyncio.run(_talk(f"http://127.0.0.1:{port}", codes))
    finally:
        server.terminate()
        server.wait(timeout=TIMEOUT_S)
        if server.stdout is not None:
            server.stdout.close()

    kept = "".join(path.read_text() for path in (tmp_path / "data/logs").iterdir())
    for private in (*SAID, "home-asha", "home-ravi", env["HOMIE_MASTER_KEY"], *codes):
        assert private not in kept
    assert '"?"' not in kept

    everything = _homie(env, "--log", "all")
    assert everything.index("server.started") < everything.index("server.stopping")
    traces = list(dict.fromkeys(re.findall(r"tr-[0-9a-f]{12}(?=\s+request)", everything)))
    asha, ravi = (_homie(env, "--log", trace).splitlines() for trace in traces)
    assert [line.split()[3] for line in asha] == WHOLE_WAY * 2
    assert [line.split()[3] for line in ravi] == WHOLE_WAY
    assert [line.count("repeat=True") for line in asha] == [0] * 9 + [1, 0, 0]
    problems = _homie(env, "--log", "problems").splitlines()
    assert ["reason=unauthorized" in line for line in problems] == [True]

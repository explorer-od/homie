"""Four paired patches use two family lists on a real server.

Scenario: family-patches
Order: 30
"""

import asyncio
import os
import socket
import sys
from pathlib import Path

import aiohttp
import pytest

from tests.standins.patch import PartFailedError, StandInPatch

ROOT = Path(__file__).resolve().parents[2]


async def _exercise(url: str, codes: list[str], session: aiohttp.ClientSession) -> None:
    bath, kitchen, fridge, night = patches = [
        StandInPatch(name) for name in ("bathroom", "kitchen", "fridge", "nightstand")
    ]
    for patch, code in zip(patches, codes, strict=True):
        for _ in range(100):
            try:
                await patch.pair_http(url, code, session=session)
                break
            except aiohttp.ClientConnectorError:
                await asyncio.sleep(0.05)
        assert patch.patch_id
    first, other = await asyncio.gather(
        bath.say_once(url, "one", "Soap is over", session=session),
        night.say_once(url, "one", "Milk is over", session=session),
    )
    assert first.status == other.status == "done"
    assert "Soap" in first.spoken
    assert not first.shown
    assert "Milk" in other.spoken
    assert "Milk" in other.shown
    assert first.receipt_id
    assert other.receipt_id
    assert first.receipt_id != other.receipt_id
    bath.disconnect()
    bath.reconnect()
    repeat = await bath.say_once(url, "one", "Soap is over", session=session)
    assert repeat.receipt_id == first.receipt_id
    kitchen.fail_part("speaker")
    left, right = await asyncio.gather(
        kitchen.say_once(url, "two", "show list", session=session),
        fridge.say_once(url, "two", "show list", session=session),
    )
    assert left.lines == ["Soap"]
    assert right.lines == ["Milk"]
    assert left.shown
    assert right.shown
    assert not left.spoken
    assert not right.spoken
    kitchen.restore_part("speaker")
    restored = await kitchen.say_once(url, "three", "show list", session=session)
    assert restored.spoken
    assert restored.shown
    assert restored.lines == ["Soap"]
    bath.fail_part("mic")
    with pytest.raises(PartFailedError):
        await bath.say_once(url, "four", "Tea is over", session=session)
    assert all(not p.talk_held for p in patches)


async def _trial(folder: Path) -> None:
    with socket.create_server(("127.0.0.1", 0)) as free:
        port = free.getsockname()[1]
    env = {
        "PATH": os.environ["PATH"],
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(folder / "data"),
        "HOMIE_MASTER_KEY": os.urandom(32).hex(),
        "HOMIE_SWITCH_ON": str(ROOT / "items/skills/lists/item.json"),
    }
    server = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "harness.app",
        "--issue-code",
        "alpha",
        "--issue-code",
        "beta",
        "--codes",
        "2",
        cwd=ROOT,
        env=env,
        stdout=asyncio.subprocess.PIPE,
    )
    try:
        async with asyncio.timeout(25), aiohttp.ClientSession() as session:
            assert server.stdout is not None
            codes = [
                (await server.stdout.readline()).decode().strip().partition("code=")[2]
                for _ in range(4)
            ]
            await _exercise(f"http://127.0.0.1:{port}", codes, session)
    finally:
        if server.returncode is None:
            server.terminate()
        try:
            await asyncio.wait_for(server.wait(), timeout=5)
        except TimeoutError:
            server.kill()
            await server.wait()
            raise


@pytest.mark.proves("JOU-2", kind="again")
@pytest.mark.proves("JOU-2", kind="another's data")
def test_jou2_four_patches_keep_lists_apart_after_replay_and_speaker_loss(tmp_path: Path) -> None:
    """A retry in one home leaves the other home's list alone.

    Kind: again
    """
    asyncio.run(_trial(tmp_path))

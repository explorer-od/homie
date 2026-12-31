"""Portability matrix journey: four domains live on one unmodified build (017 R1/R6/R7/R8)."""

import asyncio
import hashlib
import json
import secrets
import socket
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import aiohttp
import pytest

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

ROOT = Path(__file__).resolve().parent.parent.parent
SHOPPING_ITEM = ROOT / "items" / "skills" / "lists" / "item.json"
HTTP_OK = 200
HTTP_FORBIDDEN = 403
PATCH_COUNT = 2
START_TIMEOUT_S = 10.0


@dataclass(frozen=True)
class _DomainSpec:
    item_id: str
    title: str
    collection: str
    verb: str
    parts: tuple[str, ...]
    reply: str


@dataclass(frozen=True)
class _PatchPeer:
    base_url: str
    token: str
    parts: tuple[str, ...]


@dataclass(frozen=True)
class _ServerCodes:
    patch_codes: tuple[str, str]
    admin_code: str


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _harness_digest() -> str:
    """SHA-256 digest of all shared harness source files to prove zero runtime edits (017 R7)."""
    digest = hashlib.sha256()
    for path in sorted((ROOT / "harness").rglob("*.py")):
        digest.update(str(path.relative_to(ROOT)).encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _make_manifest(spec: _DomainSpec) -> dict[str, Any]:
    """Build a valid homie.item/1 manifest for any domain without touching runtime code."""
    return {
        "format": "homie.item/1",
        "id": spec.item_id,
        "title": spec.title,
        "kind": "skill",
        "version": "1.0.0",
        "needs_parts": list(spec.parts),
        "collections": [spec.collection],
        "abilities": [
            {
                "id": f"{spec.item_id}.record",
                "description": f"Record {spec.title}",
                "about": "home",
                "action": "collection.add",
                "collection": spec.collection,
                "effect": "changes",
                "leaves": "no",
                "undo": "yes",
                "phrases": [
                    {
                        "language": "en",
                        "pattern": f"^{spec.verb} (?P<entry>.+?)$",
                        "reply_done": spec.reply,
                        "reply_exists": "{entry} already recorded.",
                        "reply_failed": "Could not save that.",
                    }
                ],
            }
        ],
    }


def _build_manifests(seed: str, unfam_verb: str) -> dict[str, dict[str, Any]]:
    return {
        "shopping": json.loads(SHOPPING_ITEM.read_text(encoding="utf-8")),
        "podcast": _make_manifest(
            _DomainSpec(
                f"podcast.{seed}",
                "Podcast Queue",
                f"podcasts_{seed}",
                "play",
                ("mic", "speaker"),
                "Queued {entry}.",
            )
        ),
        "plant": _make_manifest(
            _DomainSpec(
                f"plant.{seed}",
                "Plant Monitor",
                f"plants_{seed}",
                "water",
                ("mic", "screen"),
                "Logged watering for {entry}.",
            )
        ),
        "unfamiliar": _make_manifest(
            _DomainSpec(
                f"unfam.{seed}",
                f"Unfamiliar {seed}",
                f"unfam_{seed}",
                unfam_verb,
                ("mic", "screen"),
                "Tracked {entry}.",
            )
        ),
    }


async def _wait_ready(
    base_url: str, proc: subprocess.Popen[str], *, expect_admin: bool
) -> _ServerCodes:
    assert proc.stdout is not None
    patches: list[str] = []
    admin = ""
    while len(patches) < PATCH_COUNT or (expect_admin and not admin):
        line = await asyncio.wait_for(asyncio.to_thread(proc.stdout.readline), START_TIMEOUT_S)
        assert line, "server exited before printing pairing codes"
        if line.startswith("PAIRING_CODE "):
            patches.append(dict(p.split("=", 1) for p in line.split()[1:])["code"])
        elif line.startswith("APPROVER_CODE "):
            admin = dict(p.split("=", 1) for p in line.split()[1:])["code"]
    deadline = time.monotonic() + START_TIMEOUT_S
    async with aiohttp.ClientSession() as session:
        while time.monotonic() < deadline:
            try:
                async with session.get(f"{base_url}/health") as resp:
                    if resp.status == HTTP_OK:
                        return _ServerCodes((patches[0], patches[1]), admin)
            except aiohttp.ClientError:
                pass
            await asyncio.sleep(0.05)
    raise TimeoutError("server did not become healthy in time")


def _spawn_server(data_dir: Path, port: int, *, issue_admin: bool) -> subprocess.Popen[str]:
    cmd = [sys.executable, "-m", "harness.app", "--issue-code", "home-port", "--codes", "2"]
    if issue_admin:
        cmd.extend(["--approver-code", "home-port"])
    env = {
        "PATH": "",
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(data_dir),
        "HOMIE_MASTER_KEY": "portability-matrix-key-017",
        "HOMIE_MODE": "home",
    }
    return subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True)


async def _pair(
    session: aiohttp.ClientSession, base_url: str, code: str, label: str, parts: list[str]
) -> str:
    pair = Pair(format="homie.pair/1", code=code, label=label, parts=parts)
    async with session.post(f"{base_url}/pair", json=pair.model_dump()) as resp:
        assert resp.status == HTTP_OK
        body: dict[str, Any] = await resp.json()
    return str(body["token"])


async def _ask(
    session: aiohttp.ClientSession, peer: _PatchPeer, request_id: str, text: str
) -> Answer:
    headers = {"Authorization": f"Bearer {peer.token}"}
    hello = Hello(format="homie.hello/1", working_parts=list(peer.parts))
    req = Request(format="homie.request/1", request_id=request_id, text=text, held=True)
    async with session.ws_connect(f"{peer.base_url}/ws", headers=headers) as ws:
        await ws.send_str(hello.model_dump_json())
        await ws.send_str(req.model_dump_json())
        return Answer.model_validate_json(await ws.receive_str(timeout=5))


async def _install_live(
    session: aiohttp.ClientSession,
    base_url: str,
    admin_headers: dict[str, str],
    body: dict[str, Any],
) -> None:
    async with session.post(f"{base_url}/items/preview", headers=admin_headers, json=body) as r1:
        assert r1.status == HTTP_OK
        preview: dict[str, Any] = await r1.json()
        assert preview["item_id"] == body["id"]
    async with session.post(f"{base_url}/items/enable", headers=admin_headers, json=body) as r2:
        assert r2.status == HTTP_OK
        enabled: dict[str, Any] = await r2.json()
        assert enabled["enabled"] is True


async def _run_four_domains(
    base_url: str,
    codes: _ServerCodes,
    manifests: dict[str, dict[str, Any]],
    unfam_verb: str,
) -> tuple[str, str]:
    async with aiohttp.ClientSession() as session:
        admin_tok = await _pair(session, base_url, codes.admin_code, "Admin", ["screen"])
        spk_tok = await _pair(session, base_url, codes.patch_codes[0], "Bath", ["mic", "speaker"])
        scr_tok = await _pair(session, base_url, codes.patch_codes[1], "Desk", ["mic", "screen"])
        admin_hdr = {"Authorization": f"Bearer {admin_tok}"}
        spk = _PatchPeer(base_url, spk_tok, ("mic", "speaker"))
        scr = _PatchPeer(base_url, scr_tok, ("mic", "screen"))

        # Non-admin patch cannot install skills live.
        async with session.post(
            f"{base_url}/items/enable",
            headers={"Authorization": f"Bearer {spk_tok}"},
            json=manifests["podcast"],
        ) as denied:
            assert denied.status == HTTP_FORBIDDEN

        for manifest in manifests.values():
            await _install_live(session, base_url, admin_hdr, manifest)

        assert (await _ask(session, spk, "q-1", "milk is over")).status == "done"
        assert (await _ask(session, spk, "q-2", "play science")).status == "done"
        assert (await _ask(session, scr, "q-3", "play science")).status == "unsupported"
        assert (await _ask(session, scr, "q-4", "water fern")).status == "done"
        assert (await _ask(session, spk, "q-5", "water fern")).status == "unsupported"

        u_text = f"{unfam_verb} alpha"
        assert (await _ask(session, scr, "q-6", u_text)).status == "done"
        assert (await _ask(session, spk, "q-7", u_text)).status == "unsupported"

        unfam_id = str(manifests["unfamiliar"]["id"])
        async with session.post(
            f"{base_url}/items/disable", headers=admin_hdr, json={"item_id": unfam_id}
        ) as dis:
            assert dis.status == HTTP_OK
        assert (await _ask(session, scr, "q-8", u_text)).status == "unsupported"

        async with session.post(
            f"{base_url}/items/remove", headers=admin_hdr, json={"item_id": unfam_id}
        ) as rem:
            assert rem.status == HTTP_OK
        return spk_tok, scr_tok


async def _verify_after_restart(
    base_url: str, proc: subprocess.Popen[str], tokens: tuple[str, str], unfam_verb: str
) -> None:
    await _wait_ready(base_url, proc, expect_admin=False)
    spk = _PatchPeer(base_url, tokens[0], ("mic", "speaker"))
    scr = _PatchPeer(base_url, tokens[1], ("mic", "screen"))
    async with aiohttp.ClientSession() as session:
        assert (await _ask(session, spk, "r-1", "play history")).status == "done"
        assert (await _ask(session, scr, "r-2", "water aloe")).status == "done"
        assert (await _ask(session, scr, "r-3", f"{unfam_verb} beta")).status == "unsupported"


@pytest.mark.proves("JOU-2", kind="portable")
def test_jou2_four_domains_run_live_on_one_unmodified_build_and_survive_restart(
    tmp_path: Path,
) -> None:
    """017 R1/R6/R7/R8: Shopping, podcast, plant, and unfamiliar package run live on one build."""
    before_digest = _harness_digest()
    seed = secrets.token_hex(4)
    unfam_verb = f"zorb{seed}"
    manifests = _build_manifests(seed, unfam_verb)
    data_dir = tmp_path / "data"

    port1 = _free_port()
    proc1 = _spawn_server(data_dir, port1, issue_admin=True)
    try:
        base1 = f"http://127.0.0.1:{port1}"

        async def first_boot() -> tuple[str, str]:
            codes = await _wait_ready(base1, proc1, expect_admin=True)
            return await _run_four_domains(base1, codes, manifests, unfam_verb)

        tokens = asyncio.run(first_boot())
    finally:
        proc1.terminate()
        proc1.wait(timeout=5)

    assert _harness_digest() == before_digest

    port2 = _free_port()
    proc2 = _spawn_server(data_dir, port2, issue_admin=False)
    try:
        asyncio.run(_verify_after_restart(f"http://127.0.0.1:{port2}", proc2, tokens, unfam_verb))
    finally:
        proc2.terminate()
        proc2.wait(timeout=5)

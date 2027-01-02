"""Tests for 008/T05: server wiring, fact approval/deletion, retention, export & idle expiry."""

import asyncio
from pathlib import Path
from typing import cast

from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_fact_1 import Fact
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.memory_api import MemoryDeps, MemoryService
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.app.wiring import EngineLinks
from harness.ports.clock import FakeClock
from harness.ports.engine import FakeEngine
from harness.ports.storage import FakeStore
from harness.records.memory import TalkTurn
from harness.runner.job_types import JobConfig

HOME_A, HOME_B = "home-a", "home-b"
HTTP_OK, HTTP_BAD_REQUEST, HTTP_FORBIDDEN, HTTP_NOT_FOUND, HTTP_CONFLICT = 200, 400, 403, 404, 409


def _make_runtime(
    tmp_path: Path, *, store: FakeStore | None = None, clock: FakeClock | None = None
) -> tuple[HomieRuntime, FakeStore, FakeClock]:
    disk = store or FakeStore()
    clk = clock or FakeClock(1_700_000_000.0)
    settings = Settings(
        data_dir=tmp_path,
        master_key="test-master-secret-008-t05",
        host="127.0.0.1",
        port=0,
        bootstrap_home=HOME_A,
        named_homes=(HOME_A, HOME_B),
    )
    return HomieRuntime(settings, store=disk, clock=clk), disk, clk


def _pair_phone(
    rt: HomieRuntime, home_id: str, name: str, *, approver: bool = False, member: str = ""
) -> str:
    code = (
        rt.front_door.issue_code(home_id, member=member)
        if member
        else rt.front_door.issue_code(home_id, approver=approver)
    )
    msg = Pair(format="homie.pair/1", code=code, label=name, parts=["screen"])
    return rt.front_door.pair(msg, source="127.0.0.1").token


def _pair_patch(rt: HomieRuntime, home_id: str, name: str) -> tuple[str, str]:
    code = rt.front_door.issue_code(home_id)
    msg = Pair(format="homie.pair/1", code=code, label=name, parts=["speaker", "mic"])
    res = rt.front_door.pair(msg, source="127.0.0.1")
    return res.patch_id, res.token


async def _run_fact_lifecycle(
    rt: HomieRuntime, tokens: tuple[str, str, str], patch_id: str
) -> None:
    asha_tok, ravi_tok, home_b_tok = tokens
    async with TestClient(TestServer(rt.web_app())) as client:
        h_asha = {"Authorization": f"Bearer {asha_tok}"}
        h_ravi = {"Authorization": f"Bearer {ravi_tok}"}
        h_other = {"Authorization": f"Bearer {home_b_tok}"}

        resp = await client.post(
            "/memory/suggestions",
            headers=h_asha,
            json={
                "text": "Prefers oat milk from carton",
                "owner_scope": "shared",
                "owners": ["admin"],
                "source_patch_id": patch_id,
                "from_outside": True,
            },
        )
        assert resp.status == HTTP_OK
        sug1 = (await resp.json())["suggestion"]
        assert sug1["text"] == "Prefers oat milk from carton"
        assert sug1["from_outside"] is True
        assert (await (await client.get("/facts", headers=h_asha)).json())["facts"] == []

        resp2 = await client.post(
            "/memory/suggestions",
            headers=h_asha,
            json={
                "text": "Do not save this secret",
                "owner_scope": "shared",
                "owners": ["admin"],
                "source_patch_id": patch_id,
                "from_outside": False,
            },
        )
        sug2_id = (await resp2.json())["suggestion"]["suggestion_id"]
        dec_no = await client.post(
            f"/memory/suggestions/{sug2_id}/decide", headers=h_asha, json={"yes": False}
        )
        assert dec_no.status == HTTP_OK
        assert (await dec_no.json())["saved"] is False

        dec_yes = await client.post(
            f"/memory/suggestions/{sug1['suggestion_id']}/decide",
            headers=h_asha,
            json={"yes": True},
        )
        assert dec_yes.status == HTTP_OK
        fact_id = (await dec_yes.json())["fact"]["fact_id"]

        assert len((await (await client.get("/facts", headers=h_asha)).json())["facts"]) == 1
        assert (await (await client.get("/facts", headers=h_ravi)).json())["facts"] == []
        assert (await (await client.get("/facts", headers=h_other)).json())["facts"] == []
        assert (await client.delete(f"/facts/{fact_id}", headers=h_ravi)).status == HTTP_NOT_FOUND
        assert (await client.delete(f"/facts/{fact_id}", headers=h_asha)).status == HTTP_OK


def test_app_008_fact_suggestion_approval_decline_isolation_and_delete(tmp_path: Path) -> None:
    """008 R3/R4/R5/R7/R8: suggest/approve/decline, owner isolation, delete, zero log leaks."""
    rt, disk, clk = _make_runtime(tmp_path)
    tokens = (
        _pair_phone(rt, HOME_A, "Asha Phone", approver=True),
        _pair_phone(rt, HOME_A, "Ravi Phone", member="ravi"),
        _pair_phone(rt, HOME_B, "Other Home", approver=True),
    )
    patch_id, _ = _pair_patch(rt, HOME_A, "Kitchen")
    asyncio.run(_run_fact_lifecycle(rt, tokens, patch_id))

    rt2, _, _ = _make_runtime(tmp_path, store=disk, clock=clk)
    assert rt2.memory.facts_for_person(HOME_A, "admin") == []
    log_text = "".join(p.read_text(encoding="utf-8") for p in tmp_path.glob("logs/*"))
    assert "oat milk" not in log_text
    assert "Do not save this secret" not in log_text


async def _run_retention_and_export(
    rt: HomieRuntime, admin_tok: str, ravi_tok: str, patch_id: str
) -> None:
    async with TestClient(TestServer(rt.web_app())) as client:
        h_admin = {"Authorization": f"Bearer {admin_tok}"}
        h_ravi = {"Authorization": f"Bearer {ravi_tok}"}

        assert (
            await client.post(
                "/memory/retention", headers=h_ravi, json={"patch_id": patch_id, "mode": "1d"}
            )
        ).status == HTTP_FORBIDDEN
        assert (
            await client.post(
                "/memory/retention", headers=h_admin, json={"patch_id": patch_id, "mode": "1d"}
            )
        ).status == HTTP_OK

        shared_grant = {
            "action": "grant",
            "data_class": "facts",
            "owner_scope": "shared",
            "owner": "shared",
            "provider_receiver": "gemini",
        }
        assert (
            await client.post("/memory/export", headers=h_ravi, json=shared_grant)
        ).status == HTTP_FORBIDDEN
        r_grant = await client.post("/memory/export", headers=h_admin, json=shared_grant)
        assert r_grant.status == HTTP_OK
        gid = (await r_grant.json())["grant"]["grant_id"]

        r_pers = await client.post(
            "/memory/export",
            headers=h_ravi,
            json={
                "action": "grant",
                "data_class": "facts",
                "owner_scope": "personal",
                "owner": "ravi",
                "provider_receiver": "gemini",
            },
        )
        assert r_pers.status == HTTP_OK
        assert (
            await client.post(
                "/memory/export", headers=h_admin, json={"action": "revoke", "grant_id": gid}
            )
        ).status == HTTP_OK

        r_state = await client.get("/memory", headers=h_admin)
        assert r_state.status == HTTP_OK
        state = await r_state.json()
        assert state["retention"][patch_id] == "1d"
        assert state["is_admin"] is True


def test_app_008_retention_export_authorization_and_idle_expiry(tmp_path: Path) -> None:
    """008 R1/R2/R9: member cannot approve shared export; startup + tick purge >24h idle talk."""
    rt, disk, clk = _make_runtime(tmp_path)
    admin_tok = _pair_phone(rt, HOME_A, "Admin Phone", approver=True)
    ravi_tok = _pair_phone(rt, HOME_A, "Ravi Phone", member="ravi")
    patch_id, patch_tok = _pair_patch(rt, HOME_A, "Kitchen")
    asyncio.run(_run_retention_and_export(rt, admin_tok, ravi_tok, patch_id))

    # Automatic scheduler-tick expiry: store 1d talk, advance >24h, trigger tick (no read).
    rt.memory.append_talk(
        HOME_A, patch_id, "shared", TalkTurn("user", "old idle phrase", int(clk.now(deadline_s=1)))
    )
    assert disk.get_kv(HOME_A, "recent_talk", f"{patch_id}|shared", deadline_s=1.0) is not None
    clk.advance(86_401.0)
    caller = rt.front_door.verify(patch_tok, source="127.0.0.1")
    rt.waiting_items(caller)
    assert disk.get_kv(HOME_A, "recent_talk", f"{patch_id}|shared", deadline_s=1.0) is None

    # Automatic startup expiry: store 1d talk, advance >24h, restart runtime (no read/purge).
    rt.memory.append_talk(
        HOME_A, patch_id, "shared", TalkTurn("user", "startup expire", int(clk.now(deadline_s=1)))
    )
    assert disk.get_kv(HOME_A, "recent_talk", f"{patch_id}|shared", deadline_s=1.0) is not None
    clk.advance(86_401.0)
    _make_runtime(tmp_path, store=disk, clock=clk)
    assert disk.get_kv(HOME_A, "recent_talk", f"{patch_id}|shared", deadline_s=1.0) is None


def test_app_008_memory_api_validation_and_authorization_edges(tmp_path: Path) -> None:
    """008 T05: cover validation errors, non-phone callers, personal decisions, and revoke auth."""
    rt, _, _ = _make_runtime(tmp_path)
    admin = rt.front_door.verify(_pair_phone(rt, HOME_A, "A", approver=True), source="127.0.0.1")
    ravi = rt.front_door.verify(_pair_phone(rt, HOME_A, "R", member="ravi"), source="127.0.0.1")
    patch_id, patch_tok = _pair_patch(rt, HOME_A, "Kitchen")
    patch = rt.front_door.verify(patch_tok, source="127.0.0.1")
    api = rt.memory_api

    assert api.handle(patch, "state", {})[0] == HTTP_FORBIDDEN
    assert api.handle(admin, "unknown_action", {})[0] == HTTP_NOT_FOUND
    assert api.handle(admin, "fact_delete", {"fact_id": ""})[0] == HTTP_BAD_REQUEST
    assert api.handle(admin, "suggest", {"text": ""})[0] == HTTP_BAD_REQUEST
    assert api.handle(admin, "decide", {"suggestion_id": 1, "yes": True})[0] == HTTP_BAD_REQUEST
    assert (
        api.handle(admin, "decide", {"suggestion_id": "missing", "yes": True})[0] == HTTP_NOT_FOUND
    )
    assert (
        api.handle(admin, "retention", {"patch_id": patch_id, "mode": "bad"})[0] == HTTP_BAD_REQUEST
    )
    assert api.handle(admin, "retention", {"patch_id": "ghost", "mode": "1d"})[0] == HTTP_NOT_FOUND
    assert api.handle(admin, "export", {"action": "bad"})[0] == HTTP_BAD_REQUEST
    assert (
        api.handle(admin, "export", {"action": "grant", "data_class": "bad"})[0] == HTTP_BAD_REQUEST
    )
    assert api.handle(admin, "export", {"action": "revoke", "grant_id": ""})[0] == HTTP_BAD_REQUEST
    assert (
        api.handle(admin, "export", {"action": "revoke", "grant_id": "none"})[0] == HTTP_NOT_FOUND
    )

    s_status, s_body = api.handle(
        ravi,
        "suggest",
        {
            "text": "Ravi likes tea",
            "owner_scope": "personal",
            "owners": ["ravi"],
            "source_patch_id": patch_id,
        },
    )
    assert s_status == HTTP_OK
    sid = str(cast("dict[str, object]", s_body["suggestion"])["suggestion_id"])
    assert api.handle(admin, "decide", {"suggestion_id": sid, "yes": True})[0] == HTTP_FORBIDDEN
    assert api.handle(ravi, "state", {})[0] == HTTP_OK

    _, g_body = api.handle(
        admin,
        "export",
        {
            "action": "grant",
            "data_class": "facts",
            "owner_scope": "shared",
            "owner": "shared",
            "provider_receiver": "gemini",
        },
    )
    gid = str(cast("dict[str, object]", g_body["grant"])["grant_id"])
    assert api.handle(ravi, "export", {"action": "revoke", "grant_id": gid})[0] == HTTP_FORBIDDEN


def test_app_008_memory_api_fact_cap_forget_home_and_provider_startup(tmp_path: Path) -> None:
    """008 T05: 200-fact limit returns 409, forget_home clears suggestions, startup logs."""
    rt, _, clk = _make_runtime(tmp_path)
    ravi = rt.front_door.verify(_pair_phone(rt, HOME_A, "R", member="ravi"), source="127.0.0.1")
    patch_id, _ = _pair_patch(rt, HOME_A, "Kitchen")
    api = rt.memory_api
    _, s_body = api.handle(
        ravi,
        "suggest",
        {
            "text": "Overflow fact",
            "owner_scope": "personal",
            "owners": ["ravi"],
            "source_patch_id": patch_id,
        },
    )
    sid = str(cast("dict[str, object]", s_body["suggestion"])["suggestion_id"])
    for i in range(200):
        rt.memory.save_fact(
            HOME_A,
            Fact(
                format="homie.fact/1",
                fact_id=f"f-{i}",
                owner_scope="shared",
                owners=["admin"],
                text=f"fact {i}",
                created_at=int(clk.now(deadline_s=1.0)),
                source_patch_id=patch_id,
                from_outside=False,
            ),
        )
    assert api.handle(ravi, "decide", {"suggestion_id": sid, "yes": True})[0] == HTTP_CONFLICT
    api.handle(
        ravi,
        "suggest",
        {
            "text": "Cleared on erase",
            "owner_scope": "personal",
            "owners": ["ravi"],
            "source_patch_id": patch_id,
        },
    )
    api.forget_home(HOME_A)
    assert api.handle(ravi, "state", {})[1]["pending_facts"] == []
    deps = MemoryDeps(rt.front_door, rt.memory, rt.export_grants, rt.records, clk, "gemini")
    MemoryService(deps).startup((HOME_A,), system_home="_system")


def test_app_008_server_lifecycle_purges_idle_talk_without_connected_clients(
    tmp_path: Path,
) -> None:
    """008 R2: running server purges >24h encrypted talk with zero WebSockets, reads, or restart."""
    rt, disk, clk = _make_runtime(tmp_path)
    patch_id, _ = _pair_patch(rt, HOME_A, "Kitchen")
    rt.memory.set_retention(HOME_A, patch_id, "1d")
    rt.memory.append_talk(
        HOME_A, patch_id, "shared", TalkTurn("user", "idle timer talk", int(clk.now(deadline_s=1)))
    )
    assert disk.get_kv(HOME_A, "recent_talk", f"{patch_id}|shared", deadline_s=1.0) is not None

    async def scenario() -> None:
        async with TestServer(rt.web_app()):
            clk.advance(86_405.0)
            await asyncio.sleep(0.15)

    asyncio.run(scenario())
    assert disk.get_kv(HOME_A, "recent_talk", f"{patch_id}|shared", deadline_s=1.0) is None


def test_app_008_model_request_queues_fact_suggestion_and_phone_approves(tmp_path: Path) -> None:
    """008 R3/R7: model REMEMBER: suggestion enters phone queue with verified scope and origin."""
    disk = FakeStore()
    clk = FakeClock(1_700_000_000.0)
    eng = FakeEngine()
    settings = Settings(
        data_dir=tmp_path,
        master_key="test-master-secret-008-t05",
        host="127.0.0.1",
        port=0,
        bootstrap_home=HOME_A,
        named_homes=(HOME_A, HOME_B),
        engine=EngineSettings(kind="local", model="test", config=JobConfig()),
    )
    rt = HomieRuntime(settings, store=disk, clock=clk, links=EngineLinks(engine=eng))
    admin_tok = _pair_phone(rt, HOME_A, "Admin", approver=True)
    patch_id, patch_tok = _pair_patch(rt, HOME_A, "Kitchen")
    patch_caller = rt.front_door.verify(patch_tok, source="127.0.0.1")
    admin_caller = rt.front_door.verify(admin_tok, source="127.0.0.1")

    def _req(rid: str, text: str) -> Request:
        return Request(
            format="homie.request/1", request_id=rid, text=text, held=True, language="en"
        )

    eng.script = ["Noted.\nREMEMBER: We buy oat milk", "REMEMBER: ", "Just a plain answer."]
    r1 = rt.handle_request(patch_caller, _req("m1", "Remember oat milk"))
    assert "REMEMBER:" not in r1.spoken
    assert rt.memory.facts_for_person(HOME_A, "admin") == []
    rt.handle_request(patch_caller, _req("m2", "Hi"))
    rt.handle_request(patch_caller, _req("m3", "Hi2"))

    _, state = rt.memory_api.handle(admin_caller, "state", {})
    pending = cast("list[dict[str, object]]", state["pending_facts"])
    assert len(pending) == 1
    assert pending[0]["text"] == "We buy oat milk"
    assert pending[0]["source_patch_id"] == patch_id
    assert pending[0]["owner_scope"] == "shared"

    dec_st, _ = rt.memory_api.handle(
        admin_caller, "decide", {"suggestion_id": pending[0]["suggestion_id"], "yes": True}
    )
    assert dec_st == HTTP_OK
    assert [f.text for f in rt.memory.facts_for_person(HOME_A, "admin")] == ["We buy oat milk"]

"""Tests for admin member-code and patch-ownership API (018 R4)."""

import asyncio
import json
from pathlib import Path
from typing import cast

import pytest
from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_pair_1 import Pair
from harness.adapters.web.http_server import HttpAuthError
from harness.app.members_api import MembersService
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.front_door.keys import KEY_LIST, SYSTEM_HOME

_KEY = "d" * 64
_OK, _BAD, _UNAUTH, _FORBID, _NOT_FOUND, _LIMIT, _UNAVAIL = 200, 400, 401, 403, 404, 429, 503


def _rt(tmp_path: Path, *homes: str) -> HomieRuntime:
    return HomieRuntime(
        Settings(
            data_dir=tmp_path / "data",
            master_key=_KEY,
            host="127.0.0.1",
            port=0,
            bootstrap_home=homes[0],
            named_homes=homes,
        )
    )


def _pair(
    rt: HomieRuntime, home: str, label: str, *, approver: bool = False, member: str = ""
) -> tuple[str, str]:
    code = rt.front_door.issue_code(home, approver=approver, member=member)
    parts = ["screen"] if (approver or member) else ["mic", "speaker"]
    res = rt.front_door.pair(
        Pair(format="homie.pair/1", code=code, label=label, parts=parts), source=f"{home}-{label}"
    )
    return res.patch_id, res.token


def _req(
    rt: HomieRuntime, method: str, path: str, token: str | None = None, body: object | None = None
) -> tuple[int, dict[str, object]]:
    async def _go() -> tuple[int, dict[str, object]]:
        hdrs = {"Authorization": f"Bearer {token}"} if token is not None else {}
        async with TestClient(TestServer(rt.web_app())) as client:
            if method == "GET":
                resp = await client.get(path, headers=hdrs)
            elif isinstance(body, str):
                resp = await client.post(path, headers=hdrs, data=body)
            else:
                resp = await client.post(path, headers=hdrs, json=body)
            return resp.status, cast("dict[str, object]", await resp.json())

    return asyncio.run(_go())


def test_app_018_members_enforces_admin_auth_and_home_isolation(tmp_path: Path) -> None:
    """018 R4: Only verified admins may manage members/patches; homes stay strictly isolated."""
    rt = _rt(tmp_path, "home-a", "home-b")
    _, admin_a = _pair(rt, "home-a", "admin-a", approver=True)
    _, member_a = _pair(rt, "home-a", "asha-phone", member="asha")
    patch_a, tok_patch_a = _pair(rt, "home-a", "nightstand")
    patch_b, _ = _pair(rt, "home-b", "kitchen-b")
    _pair(rt, "home-b", "b-phone", member="ravi")

    bad_auth = f"invalid-{patch_a}"
    assert _req(rt, "GET", "/patches")[0] == _UNAUTH
    assert _req(rt, "GET", "/patches", token=bad_auth)[0] == _UNAUTH
    assert _req(rt, "POST", "/members/code", body={"member": "x"})[0] == _UNAUTH
    for tok in (member_a, tok_patch_a):
        assert _req(rt, "GET", "/patches", token=tok)[0] == _FORBID
        assert _req(rt, "POST", "/members/code", token=tok, body={"member": "z"})[0] == _FORBID
        own_body = {"patch_id": patch_a, "personal": True, "people": ["asha"]}
        assert _req(rt, "POST", "/patches/ownership", token=tok, body=own_body)[0] == _FORBID

    st, snap = _req(rt, "GET", "/patches", token=admin_a)
    assert st == _OK
    assert snap["members"] == ["admin", "asha"]
    patches = cast("list[dict[str, object]]", snap["patches"])
    assert [p["patch_id"] for p in patches] == [patch_a]
    # Cross-home patch and cross-home member are refused.
    cross_p = {"patch_id": patch_b, "personal": True, "people": ["asha"]}
    cross_m = {"patch_id": patch_a, "personal": True, "people": ["ravi"]}
    assert _req(rt, "POST", "/patches/ownership", token=admin_a, body=cross_p)[0] == _BAD
    assert _req(rt, "POST", "/patches/ownership", token=admin_a, body=cross_m)[0] == _BAD


def test_app_018_members_validates_inputs_and_auth_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """018 R4: Malformed JSON, unknown fields, bad names/ownership, and auth errors fail safely."""
    rt = _rt(tmp_path, "home-v")
    _, admin = _pair(rt, "home-v", "admin", approver=True)
    patch_id, _ = _pair(rt, "home-v", "desk")
    svc = MembersService(rt.front_door)
    caller = rt.front_door.verify(admin, source="v")
    assert svc.handle(caller, "unknown", {})[0] == _NOT_FOUND
    assert svc.handle(object(), "patches", {})[0] == _FORBID

    for bad_body in ("{not json", json.dumps(["list"])):
        assert _req(rt, "POST", "/members/code", token=admin, body=bad_body)[0] == _BAD
    for payload in (
        {"member": "ok", "extra": 1},
        {"member": "   "},
        {"member": 123},
        {"member": "admin"},
    ):
        assert _req(rt, "POST", "/members/code", token=admin, body=payload)[0] == _BAD
    bad_own: tuple[dict[str, object], ...] = (
        {"patch_id": patch_id, "personal": True, "people": [], "extra": 1},
        {"patch_id": "", "personal": False, "people": []},
        {"patch_id": patch_id, "personal": "yes", "people": []},
        {"patch_id": patch_id, "personal": True, "people": "admin"},
        {"patch_id": patch_id, "personal": True, "people": [" "]},
        {"patch_id": patch_id, "personal": True, "people": []},
    )
    for payload in bad_own:
        assert _req(rt, "POST", "/patches/ownership", token=admin, body=payload)[0] == _BAD

    # Rate-limited and unavailable verify errors map to 429 and 503.
    def _raise_limit(_t: str, _s: str) -> object:
        raise HttpAuthError(_LIMIT, "rate_limited")

    def _raise_unavail(_t: str, _s: str) -> object:
        raise HttpAuthError(_UNAVAIL, "unavailable")

    monkeypatch.setattr(rt.web_door, "verify", _raise_limit)
    assert _req(rt, "GET", "/patches", token=admin)[0] == _LIMIT
    monkeypatch.setattr(rt.web_door, "verify", _raise_unavail)
    assert _req(rt, "GET", "/patches", token=admin)[0] == _UNAVAIL


def test_app_018_members_code_and_personal_patch_persist_across_restart(tmp_path: Path) -> None:
    """018 R4: Admin creates member code, member pairs, and personal patch survives restart."""
    rt1 = _rt(tmp_path, "home-p")
    _, admin = _pair(rt1, "home-p", "admin-phone", approver=True)
    patch_id, _ = _pair(rt1, "home-p", "nightstand")
    removed_id, _ = _pair(rt1, "home-p", "old-patch")
    rt1.front_door.remove("home-p", removed_id)

    st, issued = _req(rt1, "POST", "/members/code", token=admin, body={"member": "asha"})
    assert st == _OK
    code = str(issued["code"])
    assert code.startswith("PAIR-")
    pair_res = rt1.front_door.pair(
        Pair(format="homie.pair/1", code=code, label="asha-phone", parts=["screen"]), source="asha"
    )
    assert pair_res.home_id == "home-p"

    st, snap = _req(
        rt1,
        "POST",
        "/patches/ownership",
        token=admin,
        body={"patch_id": patch_id, "personal": True, "people": ["asha"]},
    )
    assert st == _OK
    patches = cast("list[dict[str, object]]", snap["patches"])
    assert patches == [
        {
            "patch_id": patch_id,
            "label": "nightstand",
            "parts": ["mic", "speaker"],
            "personal": True,
            "people": ["asha"],
        }
    ]

    # Restart HomieRuntime on the same encrypted SQLCipher store.
    rt2 = _rt(tmp_path, "home-p")
    st2, snap2 = _req(rt2, "GET", "/patches", token=admin)
    assert st2 == _OK
    assert snap2["patches"] == patches
    assert "asha" in cast("list[str]", snap2["members"])

    # Clearing personal ownership makes the patch shared again.
    st3, snap3 = _req(
        rt2,
        "POST",
        "/patches/ownership",
        token=admin,
        body={"patch_id": patch_id, "personal": False, "people": []},
    )
    assert st3 == _OK
    p3 = cast("list[dict[str, object]]", snap3["patches"])[0]
    assert p3["personal"] is False
    assert p3["people"] == []


def test_app_018_list_patches_skips_orphaned_records(tmp_path: Path) -> None:
    """018 R4: Orphaned patch records or key-list entries are skipped safely by list_patches."""
    rt = _rt(tmp_path, "home-o")
    patch_id, _ = _pair(rt, "home-o", "nightstand")
    raw_patch = rt.records.get_kv("home-o", "patches", patch_id)
    assert raw_patch is not None
    digest = str(json.loads(raw_patch)["digest"])
    rt.records.delete_kv("home-o", "patches", patch_id)
    assert rt.front_door.list_patches("home-o") == []
    rt.records.delete_kv(SYSTEM_HOME, KEY_LIST, digest)
    assert rt.front_door.list_patches("home-o") == []

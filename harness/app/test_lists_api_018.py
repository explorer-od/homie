"""Tests for authenticated phone /lists HTTP routes and ListsService (018 T03, R3)."""

import asyncio
from pathlib import Path
from typing import Any

from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_pair_1 import Pair
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.app.engine_settings import EngineSettings
from harness.app.owner import switch_on
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.runner.job_types import JobConfig

MASTER = "test-master-secret-lists-api-018"
LISTS_JSON = Path(__file__).resolve().parents[2] / "items" / "skills" / "lists" / "item.json"
HTTP_OK, HTTP_BAD, HTTP_UNAUTH, HTTP_FORBIDDEN, HTTP_NOT_FOUND, HTTP_CONFLICT = (
    200,
    400,
    401,
    403,
    404,
    409,
)


def _make_runtime(tmp_path: Path, *, sqlcipher: bool = False, home: str = "home-a") -> HomieRuntime:
    store = SqlCipherStore(tmp_path / "db", MASTER) if sqlcipher else FakeStore()
    rt = HomieRuntime(
        Settings(
            host="127.0.0.1",
            port=0,
            data_dir=tmp_path / "data",
            master_key=MASTER,
            bootstrap_home=home,
            engine=EngineSettings(kind="off", config=JobConfig()),
        ),
        store=store,
        clock=FakeClock(2000.0),
    )
    switch_on(rt.registry, home, (LISTS_JSON,))
    return rt


def _pair(rt: HomieRuntime, home: str, *, approver: bool = False, member: str = "") -> str:
    code = rt.front_door.issue_code(home, approver=approver, member=member)
    parts = ["screen"] if (approver or member) else ["mic"]
    return rt.front_door.pair(
        Pair(format="homie.pair/1", code=code, label="Dev", parts=parts)
    ).token


def _get(rt: HomieRuntime, path: str, *, token: str = "") -> tuple[int, dict[str, Any]]:
    async def run() -> tuple[int, dict[str, Any]]:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        async with TestClient(TestServer(rt.web_app())) as client:
            resp = await client.get(path, headers=headers)
            return resp.status, await resp.json()

    return asyncio.run(run())


def _post(
    rt: HomieRuntime, path: str, body: dict[str, Any] | str, *, token: str = ""
) -> tuple[int, dict[str, Any]]:
    async def run() -> tuple[int, dict[str, Any]]:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        async with TestClient(TestServer(rt.web_app())) as client:
            if isinstance(body, str):
                resp = await client.post(path, headers=headers, data=body)
            else:
                resp = await client.post(path, headers=headers, json=body)
            return resp.status, await resp.json()

    return asyncio.run(run())


def test_app_018_lists_auth_and_two_home_isolation(tmp_path: Path) -> None:
    """018 R3: Phone-only auth and strict two-home isolation on GET/POST /lists."""
    rt = _make_runtime(tmp_path, home="home-a")
    switch_on(rt.registry, "home-b", (LISTS_JSON,))
    patch_tok = _pair(rt, "home-a")
    phone_a = _pair(rt, "home-a", approver=True)
    member_a = _pair(rt, "home-a", member="asha")
    phone_b = _pair(rt, "home-b", approver=True)

    assert _get(rt, "/lists")[0] == HTTP_UNAUTH
    assert _post(rt, "/lists/shopping/mutate", {"action": "add", "value": "x"})[0] == HTTP_UNAUTH
    assert _get(rt, "/lists", token=patch_tok)[0] == HTTP_FORBIDDEN
    assert (
        _post(rt, "/lists/shopping/mutate", {"action": "add", "value": "x"}, token=patch_tok)[0]
        == HTTP_FORBIDDEN
    )
    assert _get(rt, "/lists", token=member_a) == (HTTP_OK, {"collections": {"shopping": []}})

    st, data = _post(
        rt,
        "/lists/shopping/mutate",
        {"action": "add", "value": "Milk", "request_id": "r1"},
        token=phone_a,
    )
    assert st == HTTP_OK
    assert [e["value"] for e in data["collections"]["shopping"]] == ["Milk"]
    assert _get(rt, "/lists", token=phone_b)[1] == {"collections": {"shopping": []}}
    assert (
        _post(rt, "/lists/shopping/mutate", {"action": "add", "value": "Tea"}, token=phone_b)[0]
        == HTTP_OK
    )
    assert [
        e["value"] for e in _get(rt, "/lists", token=phone_a)[1]["collections"]["shopping"]
    ] == ["Milk"]


def test_app_018_lists_rejects_malformed_and_unknown_inputs(tmp_path: Path) -> None:
    """018 R3: Unknown collections, bad JSON, and invalid mutations return 400/404."""
    rt = _make_runtime(tmp_path, home="home-v")
    tok = _pair(rt, "home-v", approver=True)
    assert (
        _post(rt, "/lists/unknown/mutate", {"action": "add", "value": "x"}, token=tok)[0]
        == HTTP_NOT_FOUND
    )
    bad_payloads: list[dict[str, Any] | str] = [
        "{bad",
        "[]",
        {"action": "add", "value": 123},
        {"action": "add", "value": "x", "extra": 1},
        {"action": "nope"},
        {"action": "add", "value": "   "},
        {"action": "add", "value": "a" * 201},
        {"action": "clear"},
        {"action": "remove", "entry_id": "", "expected_revision": 1},
        {"action": "edit", "entry_id": "e1", "value": "milk", "expected_revision": True},
    ]
    for payload in bad_payloads:
        assert _post(rt, "/lists/shopping/mutate", payload, token=tok)[0] == HTTP_BAD


def test_app_018_lists_revisions_and_sqlcipher_restart(tmp_path: Path) -> None:
    """018 R3: Edit/remove enforce expected_revision (409 on stale) and persist across restart."""
    rt1 = _make_runtime(tmp_path, sqlcipher=True, home="home-s")
    p1 = _pair(rt1, "home-s", approver=True)
    s1, d1 = _post(rt1, "/lists/shopping/mutate", {"action": "add", "value": "Milk"}, token=p1)
    assert s1 == HTTP_OK
    eid, rev = (
        d1["collections"]["shopping"][0]["entry_id"],
        d1["collections"]["shopping"][0]["revision"],
    )

    s2, d2 = _post(
        rt1,
        "/lists/shopping/mutate",
        {"action": "edit", "entry_id": eid, "value": "2L Milk", "expected_revision": rev},
        token=p1,
    )
    assert s2 == HTTP_OK
    rev2 = d2["collections"]["shopping"][0]["revision"]
    assert rev2 == rev + 1
    assert (
        _post(
            rt1,
            "/lists/shopping/mutate",
            {"action": "edit", "entry_id": eid, "value": "Stale", "expected_revision": rev},
            token=p1,
        )[0]
        == HTTP_CONFLICT
    )
    assert (
        _post(
            rt1,
            "/lists/shopping/mutate",
            {"action": "remove", "entry_id": eid, "expected_revision": rev},
            token=p1,
        )[0]
        == HTTP_CONFLICT
    )

    rt2 = _make_runtime(tmp_path, sqlcipher=True, home="home-s")
    p2 = _pair(rt2, "home-s", approver=True)
    items = _get(rt2, "/lists", token=p2)[1]["collections"]["shopping"]
    assert [(e["entry_id"], e["value"], e["revision"]) for e in items] == [(eid, "2L Milk", rev2)]
    assert (
        _post(
            rt2,
            "/lists/shopping/mutate",
            {"action": "remove", "entry_id": eid, "expected_revision": rev2},
            token=p2,
        )[0]
        == HTTP_OK
    )
    _post(rt2, "/lists/shopping/mutate", {"action": "add", "value": "Bread"}, token=p2)
    _post(rt2, "/lists/shopping/mutate", {"action": "add", "value": "Eggs"}, token=p2)
    s_clr, d_clr = _post(
        rt2, "/lists/shopping/mutate", {"action": "clear", "confirm": True}, token=p2
    )
    assert s_clr == HTTP_OK
    assert d_clr["collections"]["shopping"] == []

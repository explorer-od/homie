"""Live skill preview, enable, disable, removal, and pending-action blocking tests (016 T03)."""

import asyncio
import json
from pathlib import Path
from typing import Any, cast

from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.adapters.web.http_server import WebCallbacks, build_web_app
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.app.test_engine_support import FIND, HOME, SHOP, Trial
from harness.app.wiring import EngineLinks
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.log import FakeLog
from harness.ports.storage import FakeStore

ROOT = Path(__file__).resolve().parents[2]
HTTP_OK = 200
HTTP_BAD_REQUEST = 400
HTTP_UNAUTHORIZED = 401
HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404


def _unfamiliar_manifest(name: str = "podcast") -> dict[str, object]:
    source = (ROOT / "items/skills/lists/item.json").read_text()
    data: dict[str, Any] = json.loads(
        source.replace("homie.lists", f"local.{name}").replace("shopping", name)
    )
    data["needs_parts"] = ["mic", "screen"]
    ability = data["abilities"][0]
    ability["phrases"] = [
        {
            "language": "en",
            "pattern": f"^log {name} (?P<entry>.+)$",
            "reply_done": "Logged {entry}.",
            "reply_exists": "Already logged.",
            "reply_failed": "Failed.",
        }
    ]
    data["abilities"] = [ability]
    return data


def _runtime(tmp_path: Path) -> HomieRuntime:
    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path,
        master_key="test-master-key-0016",
        bootstrap_home="home-a",
        named_homes=("home-a", "home-b"),
    )
    return HomieRuntime(
        settings,
        store=FakeStore(),
        clock=FakeClock(1000.0),
        links=EngineLinks(log=FakeLog()),
    )


async def _pair(client: TestClient[Any, Any], code: str, label: str) -> str:
    body = Pair(format="homie.pair/1", code=code, label=label, parts=["mic", "screen"]).model_dump()
    resp = await client.post("/pair", json=body)
    assert resp.status == HTTP_OK
    return str((await resp.json())["token"])


async def _live_onboarding_flow(rt: HomieRuntime) -> None:
    manifest = _unfamiliar_manifest("podcast")
    async with TestClient(TestServer(rt.web_app())) as client:
        tok_a_admin = await _pair(
            client, rt.front_door.issue_code("home-a", approver=True), "Admin A"
        )
        tok_a_member = await _pair(
            client, rt.front_door.issue_code("home-a", member="ravi"), "Ravi A"
        )
        tok_a_patch = await _pair(client, rt.front_door.issue_code("home-a"), "Desk A")
        tok_b_patch = await _pair(client, rt.front_door.issue_code("home-b"), "Desk B")
        hdr = {"Authorization": f"Bearer {tok_a_admin}"}
        patch_a = rt.front_door.verify(tok_a_patch, source="127.0.0.1")
        patch_b = rt.front_door.verify(tok_b_patch, source="127.0.0.1")

        req1 = Request(
            format="homie.request/1", request_id="r-1", text="log podcast dune", held=True
        )
        assert rt.handle_request(patch_a, req1).status == "unsupported"

        prev = await client.post("/items/preview", headers=hdr, json=manifest)
        assert prev.status == HTTP_OK
        assert (await prev.json())["already_installed"] is False
        assert rt.handle_request(patch_a, req1).status == "unsupported"
        assert (
            await client.post(
                "/items/enable",
                headers={"Authorization": f"Bearer {tok_a_member}"},
                json=manifest,
            )
        ).status == HTTP_FORBIDDEN

        en = await client.post("/items/enable", headers=hdr, json=manifest)
        assert en.status == HTTP_OK
        assert (await en.json())["enabled"] is True
        ans_a = rt.handle_request(
            patch_a,
            Request(format="homie.request/1", request_id="r-2", text="log podcast dune", held=True),
        )
        assert ans_a.status == "done"
        assert "Logged dune." in ans_a.shown
        assert rt.handle_request(patch_b, req1).status == "unsupported"

        assert (
            await client.post("/items/disable", headers=hdr, json={"item_id": "local.podcast"})
        ).status == HTTP_OK
        assert rt.handle_request(patch_a, req1).status == "unsupported"
        assert (
            await client.post("/items/enable", headers=hdr, json={"item_id": "local.podcast"})
        ).status == HTTP_OK
        assert (
            await client.post("/items/remove", headers=hdr, json={"item_id": "local.podcast"})
        ).status == HTTP_OK
        assert (
            await client.post("/items/enable", headers=hdr, json={"item_id": "local.podcast"})
        ).status == HTTP_NOT_FOUND


def test_app_016_live_skill_preview_enable_disable_and_remove(tmp_path: Path) -> None:
    """016 R1/R13: Admin previews and enables an unfamiliar skill live for a paired patch."""
    asyncio.run(_live_onboarding_flow(_runtime(tmp_path)))


def test_app_016_disabling_skill_blocks_pending_approval_action(tmp_path: Path) -> None:
    """Disabling an active skill blocks a pending approval action from executing."""
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "shampoo")], "done"]
    rt = trial.runtime

    async def scenario() -> None:
        async with TestClient(TestServer(rt.web_app())) as client:
            tok_admin = await _pair(client, rt.front_door.issue_code(HOME, approver=True), "Admin")
            admin_caller = rt.front_door.verify(tok_admin, source="127.0.0.1")

            ans = rt.handle_request(
                trial.patch,
                Request(
                    format="homie.request/1", request_id="ord-1", text="order shampoo", held=True
                ),
            )
            assert ans.status == "ask"
            waiting = rt.waiting_approvals(admin_caller)
            assert len(waiting) == 1

            hdr = {"Authorization": f"Bearer {tok_admin}"}
            assert (
                await client.post("/items/disable", headers=hdr, json={"item_id": SHOP.id})
            ).status == HTTP_OK

            rt.handle_approval(admin_caller, waiting[0].model_copy(update={"decision": "yes"}))
            assert trial.tools.calls == []

    asyncio.run(scenario())


def test_app_016_items_routes_reject_invalid_payloads_and_unwired(tmp_path: Path) -> None:
    """Validation: rejects unauthenticated, malformed, duplicate abilities, missing IDs, unwired."""
    rt = _runtime(tmp_path)
    dup_item = _unfamiliar_manifest("dup")
    abilities = cast("list[Any]", dup_item["abilities"])
    dup_item["abilities"] = [*abilities, *abilities]

    async def scenario() -> None:
        async with TestClient(TestServer(rt.web_app())) as client:
            assert (await client.post("/items/preview", json={})).status == HTTP_UNAUTHORIZED
            tok = await _pair(client, rt.front_door.issue_code("home-a", approver=True), "Admin")
            hdr = {"Authorization": f"Bearer {tok}"}
            assert (await client.post("/items/preview", headers=hdr, data="{bad")).status == (
                HTTP_BAD_REQUEST
            )
            assert (await client.post("/items/preview", headers=hdr, json={})).status == (
                HTTP_BAD_REQUEST
            )
            assert (await client.post("/items/preview", headers=hdr, json=dup_item)).status == (
                HTTP_BAD_REQUEST
            )
            assert (
                await client.post("/items/enable", headers=hdr, json={"format": "homie.item/1"})
            ).status == HTTP_BAD_REQUEST
            for action in ("enable", "disable", "remove"):
                assert (
                    await client.post(f"/items/{action}", headers=hdr, json={"item_id": "  "})
                ).status == HTTP_BAD_REQUEST
                assert (
                    await client.post(f"/items/{action}", headers=hdr, json={"item_id": 123})
                ).status == HTTP_BAD_REQUEST
                assert (
                    await client.post(f"/items/{action}", headers=hdr, json={"item_id": "ghost"})
                ).status == HTTP_NOT_FOUND
            assert (await client.post("/items/unknown", headers=hdr, json={})).status == (
                HTTP_NOT_FOUND
            )

        unwired = build_web_app(
            WebCallbacks(
                pair=rt.web_door.pair,
                verify=rt.web_door.verify,
                on_hello=rt.web_door.hello,
                on_request=lambda c, r: rt.handle_request(cast("VerifiedCaller", c), r),
                on_stop=rt.stop,
                on_approval=lambda c, a: rt.handle_approval(cast("VerifiedCaller", c), a),
                waiting=lambda _c: [],
            )
        )
        async with TestClient(TestServer(unwired)) as client2:
            assert (await client2.post("/items/preview", json={})).status == HTTP_NOT_FOUND

    asyncio.run(scenario())

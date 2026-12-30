"""Server wiring for 006: caller ownership, wider yes, claiming, setup question and page (HAR-3)."""

import asyncio
import json
from http import HTTPStatus
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.arguments import make_parser
from harness.app.owner import owner_change
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings, load_settings
from harness.app.wiring import EngineLinks
from harness.front_door.door import VerifiedCaller
from harness.front_door.owners import Ownership
from harness.ports.clock import FakeClock
from harness.ports.engine import FakeEngine
from harness.ports.storage import FakeStore
from harness.ports.tools import FakeTools
from harness.runner.job_types import JobConfig
from harness.runner.test_jobs_support import FIND, lists_item, shop_item

HOME = "home-006"
MASTER = "test-master-secret-wiring-006-01"


def _settings(tmp_path: Path, *, engine_on: bool = False) -> Settings:
    return Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path / "data",
        master_key=MASTER,
        bootstrap_home=HOME,
        engine=EngineSettings(kind="fake" if engine_on else "off", config=JobConfig()),
    )


def _pair(
    runtime: HomieRuntime,
    *,
    approver: bool = False,
    member: str = "",
    label: str = "patch",
    parts: list[str] | None = None,
) -> VerifiedCaller:
    code = runtime.front_door.issue_code(HOME, approver=approver, member=member)
    paired = runtime.front_door.pair(
        Pair(format="homie.pair/1", code=code, label=label, parts=parts or ["mic", "screen"]),
        source="127.0.0.1",
    )
    return runtime.front_door.verify(paired.token, source="127.0.0.1")


def test_har3_unassigned_personal_patch_is_refused_and_gets_no_held_answers(
    tmp_path: Path,
) -> None:
    """Owner decision 2026-12-28: a personal patch with nobody on it is inaccessible."""
    (tmp_path / "data").mkdir()
    runtime = HomieRuntime(_settings(tmp_path), store=FakeStore(), clock=FakeClock(1000.0))
    runtime.registry.install(HOME, lists_item())
    runtime.registry.switch_on(HOME, "demo.col")

    asha_phone = _pair(runtime, member="asha", label="asha-phone", parts=["screen"])
    bedside = _pair(runtime, label="bedside", parts=["mic", "screen"])
    runtime.front_door.set_ownership(HOME, bedside.patch_id, ("asha",), personal=True)

    # Remove asha's last phone -> bedside becomes an unassigned personal patch.
    runtime.front_door.remove(HOME, asha_phone.patch_id)
    assert runtime.front_door.ownership(HOME, bedside.patch_id) == Ownership(
        personal=True, people=()
    )

    req = Request(format="homie.request/1", request_id="r-unassigned", text="add milk", held=True)
    ans = runtime.handle_request(bedside, req)
    assert ans.status == "refused"
    assert runtime.records.read(HOME, "col-a") == []
    assert runtime.held_answers(bedside) == []


def _engine_runtime(tmp_path: Path) -> tuple[HomieRuntime, FakeEngine]:
    (tmp_path / "data").mkdir()
    engine = FakeEngine()
    tools = FakeTools()
    tools.targets["demo"] = "http://shop-a.local/mcp"
    tools.replies[("demo", "find")] = "Rs 120"
    links = EngineLinks(engine=engine, tools=tools, reviewed_tools={("demo", "find"): "looks"})
    runtime = HomieRuntime(
        _settings(tmp_path, engine_on=True),
        store=FakeStore(),
        clock=FakeClock(1000.0),
        links=links,
    )
    runtime.registry.install(HOME, shop_item())
    runtime.registry.switch_on(HOME, "demo.shop")
    return runtime, engine


def test_har3_member_and_admin_phones_wire_offers_wider_yes_and_private_claim(
    tmp_path: Path,
) -> None:
    """Verified phones see gate offers, widen/stop grants, and claim jobs off shared patches."""
    runtime, engine = _engine_runtime(tmp_path)
    admin_phone = _pair(runtime, approver=True, label="admin-phone", parts=["screen"])
    asha_phone = _pair(runtime, member="asha", label="asha-phone", parts=["screen"])
    kitchen = _pair(runtime, label="kitchen", parts=["mic", "screen"])
    runtime.front_door.set_ownership(HOME, kitchen.patch_id, ("asha",), personal=False)

    # 1. Admin approves "always" -> next request runs unasked; stopping grant makes it ask again.
    engine.script = [[(FIND, "shampoo")], "Rs 120"]
    first = runtime.handle_request(
        kitchen,
        Request(format="homie.request/1", request_id="req-1", text="shampoo price", held=True),
    )
    assert first.status == "ask"
    asha_waiting = runtime.waiting_approvals(asha_phone)
    admin_waiting = runtime.waiting_approvals(admin_phone)
    assert len(asha_waiting) == 1
    assert asha_waiting[0].offers == ["once"]
    assert admin_waiting[0].offers == ["once", "until", "always"]

    approved = Approval.model_validate(
        admin_waiting[0].model_dump() | {"decision": "yes", "lasts": "always"}
    )
    assert runtime.handle_approval(admin_phone, approved).status == "done"

    engine.script = [[(FIND, "soap")], "Rs 60"]
    assert (
        runtime.handle_request(
            kitchen,
            Request(format="homie.request/1", request_id="req-2", text="soap price", held=True),
        ).status
        == "done"
    )

    grants = runtime.desk.grants(admin_phone)
    assert len(grants) == 1
    assert runtime.desk.stop_grant(admin_phone, grants[0].grant_id) is True
    assert runtime.desk.grants(kitchen) == []
    assert runtime.desk.stop_grant(kitchen, grants[0].grant_id) is False

    # 2. Asha answers with claim=True -> answer stays private and never queues for kitchen patch.
    engine.script = [[(FIND, "conditioner")], "Rs 180"]
    assert (
        runtime.handle_request(
            kitchen,
            Request(
                format="homie.request/1", request_id="req-3", text="conditioner price", held=True
            ),
        ).status
        == "ask"
    )
    runtime.held_answers(kitchen, consume=True)
    asha_prompt = runtime.waiting_approvals(asha_phone)[0]
    claimed = Approval.model_validate(asha_prompt.model_dump() | {"decision": "yes", "claim": True})
    assert runtime.handle_approval(asha_phone, claimed).status == "done"
    assert runtime.held_answers(kitchen) == []


def test_har3_web_app_serves_phone_page_and_enforces_allowed_hosts(tmp_path: Path) -> None:
    """HomieRuntime.web_app wires page_dir and allowed_hosts into the web adapter."""
    (tmp_path / "data").mkdir()
    page = tmp_path / "page"
    page.mkdir()
    (page / "index.html").write_text("<!doctype html><h1>Homie Phone</h1>", encoding="utf-8")
    runtime = HomieRuntime(
        _settings(tmp_path),
        store=FakeStore(),
        clock=FakeClock(1000.0),
    )

    async def run() -> None:
        app = runtime.web_app(page_dir=page, allowed_hosts=frozenset({"homie.local:8080"}))
        async with TestClient(TestServer(app)) as client:
            bad = await client.get("/", headers={"Host": "evil.example"})
            assert bad.status == HTTPStatus.FORBIDDEN
            ok = await client.get("/", headers={"Host": "homie.local:8080"})
            assert ok.status == HTTPStatus.OK
            assert "Content-Security-Policy" in ok.headers
            assert "Homie Phone" in await ok.text()

    asyncio.run(run())


def test_har3_setup_question_for_outside_tool_undo_defaults_to_ask_and_records_yes(
    tmp_path: Path, capsys: object
) -> None:
    """Switching on an MCP tool with undoable home change warns and records the owner's choice."""
    del capsys
    (tmp_path / "data").mkdir()
    runtime = HomieRuntime(_settings(tmp_path), store=FakeStore(), clock=FakeClock(1000.0))
    mcp_item = Item.model_validate(
        {
            "format": "homie.item/1",
            "id": "demo.mcp",
            "kind": "mcp",
            "version": "1.0.0",
            "title": "Local MCP",
            "abilities": [
                {
                    "id": "demo.mcp.add",
                    "action": "tool.call",
                    "connection": "local",
                    "tool": "add",
                    "about": "home",
                    "effect": "changes",
                    "leaves": "no",
                    "undo": "yes",
                    "receiver": "",
                },
                {
                    "id": "demo.mcp.send",
                    "action": "tool.call",
                    "connection": "local",
                    "tool": "send",
                    "about": "home",
                    "effect": "changes",
                    "leaves": "yes",
                    "undo": "no",
                    "receiver": "shop",
                },
            ],
        }
    )
    item_path = tmp_path / "mcp.json"
    item_path.write_text(json.dumps(mcp_item.model_dump()), encoding="utf-8")
    parser = make_parser()

    args_install = parser.parse_args(["--home", HOME, "--install", str(item_path)])
    owner_change(parser, args_install, runtime.registry, HOME)

    # Empty answer defaults to asking every time.
    args_on = parser.parse_args(["--home", HOME, "--switch-on", "demo.mcp"])
    owner_change(parser, args_on, runtime.registry, HOME, ask=lambda _q: "")
    assert runtime.registry.runs_unasked(HOME, "demo.mcp", "demo.mcp.add") is False

    # Answering "yes" records the choice against the shown choice_digest.
    owner_change(parser, args_on, runtime.registry, HOME, ask=lambda _q: "yes")
    assert runtime.registry.runs_unasked(HOME, "demo.mcp", "demo.mcp.add") is True


def test_har3_reassignment_drops_held_answer(tmp_path: Path) -> None:
    """Reassigning a personal patch discards prior held answers and filters member grants."""
    runtime, engine = _engine_runtime(tmp_path)
    admin = _pair(runtime, approver=True, label="admin", parts=["screen"])
    asha = _pair(runtime, member="asha", label="asha", parts=["screen"])
    ravi = _pair(runtime, member="ravi", label="ravi", parts=["screen"])
    bedside = _pair(runtime, label="bedside", parts=["mic", "screen"])
    kitchen = _pair(runtime, label="kitchen", parts=["mic", "screen"])
    runtime.front_door.set_ownership(HOME, bedside.patch_id, ("asha",), personal=True)
    runtime.front_door.set_ownership(HOME, kitchen.patch_id, ("asha",), personal=False)

    # Approve a held FIND on Asha's personal patch with a private marker.
    engine.script = [[(FIND, "shampoo")], "ASHA_PRIVATE_MARKER_771"]
    assert (
        runtime.handle_request(
            bedside, Request(format="homie.request/1", request_id="r-priv", text="price", held=True)
        ).status
        == "ask"
    )
    prompt = runtime.waiting_approvals(asha)[0]
    yes_once = Approval.model_validate(prompt.model_dump() | {"decision": "yes"})
    assert runtime.handle_approval(asha, yes_once).status == "done"

    # Remove Asha's last phone, check unassigned gets [], then reassign bedside to Ravi -> still []!
    runtime.front_door.remove(HOME, asha.patch_id)
    assert runtime.held_answers(bedside, consume=False) == []
    runtime.front_door.set_ownership(HOME, bedside.patch_id, ("ravi",), personal=True)
    assert runtime.held_answers(bedside, consume=False) == []

    # Admin creates a grant on kitchen (where Ravi is NOT a member); Ravi must not see it.
    engine.script = [[(FIND, "soap")], "Rs 60"]
    assert (
        runtime.handle_request(
            kitchen, Request(format="homie.request/1", request_id="r-kit", text="soap", held=True)
        ).status
        == "ask"
    )
    k_prompt = runtime.waiting_approvals(admin)[0]
    always = Approval.model_validate(k_prompt.model_dump() | {"decision": "yes", "lasts": "always"})
    assert runtime.handle_approval(admin, always).status == "done"
    assert len(runtime.desk.grants(admin)) == 1
    assert runtime.desk.grants(ravi) == []


def test_har3_cli_serves_bundled_phone(tmp_path: Path) -> None:
    """Default runtime.web_app() serves the bundled phone page with strict CSP and host guard."""
    (tmp_path / "data").mkdir()
    runtime = HomieRuntime(_settings(tmp_path), store=FakeStore(), clock=FakeClock(1000.0))

    async def run() -> None:
        async with TestClient(TestServer(runtime.web_app())) as client:
            ok = await client.get("/")
            assert ok.status == HTTPStatus.OK
            assert "Content-Security-Policy" in ok.headers
            bad = await client.get(
                "/", headers={"Host": "evil.invalid", "Origin": "http://evil.invalid"}
            )
            assert bad.status == HTTPStatus.FORBIDDEN

    asyncio.run(run())


def test_har3_member_sees_own_patch_grant(tmp_path: Path) -> None:
    """A member phone sees active grants for patches they own, not other patches."""
    runtime, engine = _engine_runtime(tmp_path)
    admin = _pair(runtime, approver=True, label="admin", parts=["screen"])
    asha = _pair(runtime, member="asha", label="asha", parts=["screen"])
    kitchen = _pair(runtime, label="kitchen", parts=["mic", "screen"])
    runtime.front_door.set_ownership(HOME, kitchen.patch_id, ("asha",), personal=False)
    engine.script = [[(FIND, "soap")], "Rs 60"]
    assert (
        runtime.handle_request(
            kitchen, Request(format="homie.request/1", request_id="r-own", text="soap", held=True)
        ).status
        == "ask"
    )
    prompt = runtime.waiting_approvals(admin)[0]
    always = Approval.model_validate(prompt.model_dump() | {"decision": "yes", "lasts": "always"})
    assert runtime.handle_approval(admin, always).status == "done"
    assert len(runtime.desk.grants(asha)) == 1


def test_har3_allowed_hosts_setting_wires_into_web_app(tmp_path: Path) -> None:
    """HOMIE_ALLOWED_HOSTS configures allowed Host headers while refusing foreign hosts."""
    data = tmp_path / "data"
    data.mkdir()
    settings = load_settings(
        {
            "HOMIE_DATA_DIR": str(data),
            "HOMIE_MASTER_KEY": "k" * 24,
            "HOMIE_ALLOWED_HOSTS": "trial:8080, 127.0.0.1:8080",
        }
    )
    assert settings.allowed_hosts == frozenset({"trial:8080", "127.0.0.1:8080"})
    runtime = HomieRuntime(settings, store=FakeStore(), clock=FakeClock(1000.0))

    async def run() -> None:
        async with TestClient(TestServer(runtime.web_app())) as client:
            ok = await client.get("/", headers={"Host": "trial:8080"})
            assert ok.status == HTTPStatus.OK
            bad = await client.get("/", headers={"Host": "evil.invalid"})
            assert bad.status == HTTPStatus.FORBIDDEN

    asyncio.run(run())


def test_har3_compose_allows_local_port_override() -> None:
    """compose.yaml interpolates LOCAL_PORT into HOMIE_ALLOWED_HOSTS for browser overrides."""
    compose = (Path(__file__).resolve().parents[2] / "compose.yaml").read_text(encoding="utf-8")
    assert "localhost:${LOCAL_PORT:-8080}" in compose
    assert "127.0.0.1:${LOCAL_PORT:-8080}" in compose

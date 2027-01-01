"""Live WebSocket personal-session claim, revocation and cleanup tests (015 T05, R1/SCR-2)."""

import asyncio
from pathlib import Path

from aiohttp import ClientWebSocketResponse
from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_preferences_1 import Preferences, PreferencesBindingsItem
from contracts.generated.homie_request_1 import Request
from harness.app.environments import ResolveOptions
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.app.wiring import EngineLinks
from harness.front_door.door import VerifiedCaller
from harness.gate.environment import Binding
from harness.ports.clock import FakeClock
from harness.ports.engine import FakeEngine
from harness.ports.storage import FakeStore
from harness.ports.tools import FakeTools
from harness.runner.job_types import JobConfig
from harness.runner.test_jobs_support import FIND, shop_item

HOME_A = "home-a"
MASTER = "test-master-secret-015-t05-live"


def _make_runtime(tmp_path: Path, script: list[list[tuple[str, str]] | str]) -> HomieRuntime:
    engine, tools = FakeEngine(), FakeTools()
    tools.targets["demo"] = "http://shop-a.local/mcp"
    tools.replies[("demo", "find")] = "Rs 120"
    engine.script = list(script)
    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path / "data",
        master_key=MASTER,
        bootstrap_home=HOME_A,
        engine=EngineSettings(kind="fake", config=JobConfig()),
    )
    links = EngineLinks(engine=engine, tools=tools, reviewed_tools={("demo", "find"): "looks"})
    rt = HomieRuntime(settings, store=FakeStore(), clock=FakeClock(1000.0), links=links)
    rt.registry.install(HOME_A, shop_item())
    rt.registry.switch_on(HOME_A, "demo.shop")
    rt.make_trial()
    return rt


def _pair(
    rt: HomieRuntime, home: str, *, approver: bool = False, member: str = "", label: str = "p"
) -> tuple[VerifiedCaller, str]:
    code = rt.front_door.issue_code(home, approver=approver, member=member)
    paired = rt.front_door.pair(
        Pair(format="homie.pair/1", code=code, label=label, parts=["screen"])
    )
    return rt.front_door.verify(paired.token), paired.token


def _assert_revoked_denied(rt: HomieRuntime, patch_id: str, job_id: str) -> None:
    assert rt.environments.active_session(HOME_A, patch_id, job_id=job_id) is None
    sel = rt.environments.resolve_binding(
        HOME_A,
        patch_id,
        "shopping",
        ResolveOptions(
            permitted=frozenset({Binding(HOME_A, "", "list.family")}),
            personal_job=True,
            job_id=job_id,
        ),
    )
    assert sel.source == "deny"


async def _reply_past_closed(ws: ClientWebSocketResponse, closed_id: str) -> Answer:
    """The reply to what this phone sent, past the notice that the answered card closed."""
    answer = Answer.model_validate_json(await ws.receive_str())
    if answer.shown == "This question is closed.":
        assert answer.request_id == closed_id
        answer = Answer.model_validate_json(await ws.receive_str())
    return answer


async def _run_revoke_flow(
    rt: HomieRuntime,
    asha: VerifiedCaller,
    bath: VerifiedCaller,
    tokens: tuple[str, str, str],
) -> None:
    bath_tok, asha_tok, admin_tok = tokens
    hello = Hello(format="homie.hello/1", working_parts=["screen"]).model_dump_json()
    req = Request(
        format="homie.request/1",
        request_id="req-claim-1",
        text="find shampoo",
        language="en",
        held=True,
    ).model_dump_json()
    async with (
        TestClient(TestServer(rt.web_app())) as client,
        client.ws_connect("/ws", protocols=("homie.v1", f"homie.token.{bath_tok}")) as ws_b,
        client.ws_connect("/ws", protocols=("homie.v1", f"homie.token.{asha_tok}")) as ws_a,
        client.ws_connect("/ws", protocols=("homie.v1", f"homie.token.{admin_tok}")) as ws_adm,
    ):
        for ws in (ws_b, ws_a, ws_adm):
            await ws.send_str(hello)
        for ws in (ws_a, ws_adm):
            for _ in range(2):
                await ws.receive_str()
        await ws_b.send_str(req)
        assert Answer.model_validate_json(await ws_b.receive_str()).status == "ask"
        ask1 = Approval.model_validate_json(await ws_a.receive_str())
        _ = Approval.model_validate_json(await ws_adm.receive_str())
        await ws_a.send_str(
            ask1.model_copy(update={"decision": "yes", "claim": True}).model_dump_json()
        )
        assert Answer.model_validate_json(await ws_a.receive_str()).status == "ask"
        followup = Approval.model_validate_json(await ws_a.receive_str())
        assert followup.job_id == ask1.job_id
        live = rt.environments.active_session(HOME_A, bath.patch_id, job_id=ask1.job_id)
        assert live is not None
        assert live.person == "asha"
        ask2 = ask1.model_copy(update={"approval_id": "ask-step-2", "decision": "yes"})
        await ws_adm.send_str(ask2.model_dump_json())
        hijack = await _reply_past_closed(ws_adm, ask1.approval_id)
        assert hijack.status == "refused"
        assert "claiming phone" in hijack.shown
        rt.front_door.remove(HOME_A, asha.patch_id)
        _assert_revoked_denied(rt, bath.patch_id, ask1.job_id)
        await ws_adm.send_str(ask2.model_dump_json())
        ended = await _reply_past_closed(ws_adm, ask1.approval_id)
        assert ended.status == "refused"
        assert "Personal session ended" in ended.shown
        await ws_a.send_str(hello)
        assert (await ws_a.receive()).type.name in ("CLOSE", "CLOSED")


def test_scr2_revoke_mid_job_over_the_socket_ends_the_personal_session(tmp_path: Path) -> None:
    """Pair a member, claim a job over /ws, revoke the phone mid-job; next step is refused."""
    rt = _make_runtime(tmp_path, [[(FIND, "shampoo")], [(FIND, "conditioner")], "All done"])
    _admin, admin_tok = _pair(rt, HOME_A, approver=True, label="admin-phone")
    asha, asha_tok = _pair(rt, HOME_A, member="asha", label="asha-phone")
    bath, bath_tok = _pair(rt, HOME_A, label="bathroom")
    rt.front_door.set_ownership(HOME_A, bath.patch_id, ("asha",), personal=False)
    asyncio.run(_run_revoke_flow(rt, asha, bath, (bath_tok, asha_tok, admin_tok)))
    rt.front_door.erase_home(HOME_A)
    assert rt.environments.active_session(HOME_A, bath.patch_id, job_id="any") is None


def test_har3_claimed_session_completes_and_erases_cleanly(tmp_path: Path) -> None:
    """Claiming phone finishes its own job, revoking mid-job refuses directly, and erase clears."""
    rt = _make_runtime(tmp_path, [[(FIND, "shampoo")], [(FIND, "soap")], "All done"])
    asha, _ = _pair(rt, HOME_A, member="asha", label="asha-phone")
    bath, _ = _pair(rt, HOME_A, label="bathroom")
    rt.front_door.set_ownership(HOME_A, bath.patch_id, ("asha",), personal=False)

    req = Request(
        format="homie.request/1",
        request_id="r-fin-1",
        text="find shampoo",
        language="en",
        held=True,
    )
    assert rt.handle_request(bath, req).status == "ask"
    ask1 = rt.waiting_approvals(asha)[0]
    assert (
        rt.handle_approval(asha, ask1.model_copy(update={"decision": "yes", "claim": True})).status
        == "ask"
    )
    ask2 = rt.waiting_approvals(asha)[0]
    assert rt.handle_approval(asha, ask2.model_copy(update={"decision": "yes"})).status == "done"
    assert rt.environments.active_session(HOME_A, bath.patch_id, job_id=ask1.job_id) is None

    ghost = ask1.model_copy(
        update={"approval_id": "missing-id", "job_id": "other-job", "decision": "yes"}
    )
    assert rt.handle_approval(asha, ghost).status == "failed"

    assert rt.environments.start_session(asha, bath.patch_id, job_id="job-live-rev") is not None
    assert rt.handle_approval(asha, ghost).status == "failed"
    rt.front_door.remove(HOME_A, asha.patch_id)
    rev = ask1.model_copy(
        update={"approval_id": "rev-1", "job_id": "job-live-rev", "decision": "yes"}
    )
    assert rt.handle_approval(asha, rev).status == "refused"

    asha2, _ = _pair(rt, HOME_A, member="asha", label="asha-phone-2")
    rt.front_door.set_ownership(HOME_A, bath.patch_id, ("asha",), personal=False)
    assert rt.environments.start_session(asha2, bath.patch_id, job_id="job-erase") is not None
    rt.front_door.erase_home(HOME_A)
    assert rt.environments.active_session(HOME_A, bath.patch_id, job_id="job-erase") is None


def test_har3_parallel_claims_on_same_patch_do_not_overwrite(tmp_path: Path) -> None:
    """Two parallel jobs claimed on the same patch remain independently active."""
    rt = _make_runtime(tmp_path, ["Done"])
    asha, _ = _pair(rt, HOME_A, member="asha", label="asha-phone")
    ravi, _ = _pair(rt, HOME_A, member="ravi", label="ravi-phone")
    bath, _ = _pair(rt, HOME_A, label="bathroom")
    rt.front_door.set_ownership(HOME_A, bath.patch_id, ("asha", "ravi"), personal=False)

    assert rt.environments.start_session(asha, bath.patch_id, job_id="job-1") is not None
    assert rt.environments.start_session(ravi, bath.patch_id, job_id="job-2") is not None
    s1 = rt.environments.active_session(HOME_A, bath.patch_id, job_id="job-1")
    s2 = rt.environments.active_session(HOME_A, bath.patch_id, job_id="job-2")
    assert s1 is not None
    assert s2 is not None
    assert s1.person == "asha"
    assert s2.person == "ravi"


def _save_slot(
    rt: HomieRuntime, caller: VerifiedCaller, scope: str, ref: str, *, slot: str = "default"
) -> None:
    prefs = Preferences(
        format="homie.preferences/1",
        revision=0,
        bindings=[PreferencesBindingsItem(slot=slot, reference=ref)],
    )
    assert (
        rt.environments.edit_settings(caller, "family" if scope == "family" else "personal", prefs)
        == "saved"
    )


def test_har3_live_selection_changes_destination_and_denies_revoked(tmp_path: Path) -> None:
    """Live pipeline resolves slot bindings, switches on personal session, denies revoked."""
    rt = _make_runtime(tmp_path, ["Done", "Done", "Done"])
    admin, _ = _pair(rt, HOME_A, approver=True, label="admin")
    asha, _ = _pair(rt, HOME_A, member="asha", label="asha")
    bath, _ = _pair(rt, HOME_A, label="bathroom")
    rt.front_door.set_ownership(HOME_A, bath.patch_id, ("asha",), personal=False)
    mem = rt.front_door.membership_of(HOME_A, asha.patch_id)

    fam_b = Binding(HOME_A, "", "dest.family")
    pers_b = Binding(HOME_A, mem, "dest.asha")
    rt.environments.allow_binding(fam_b)
    rt.environments.allow_binding(pers_b)
    _save_slot(rt, admin, "family", "dest.family")
    _save_slot(rt, asha, "personal", "dest.asha")

    # Without personal session -> family destination selected.
    req1 = Request(
        format="homie.request/1", request_id="r-sel-1", text="hello", language="en", held=True
    )
    assert rt.handle_request(bath, req1).status == "done"
    sel1 = rt.environments.last_selection(HOME_A, bath.patch_id)
    assert sel1 is not None
    assert sel1.binding == fam_b

    # With active personal session -> personal destination selected.
    assert rt.environments.start_session(asha, bath.patch_id, job_id="r-sel-2") is not None
    req2 = Request(
        format="homie.request/1", request_id="r-sel-2", text="hello", language="en", held=True
    )
    assert rt.handle_request(bath, req2).status == "done"
    sel2 = rt.environments.last_selection(HOME_A, bath.patch_id)
    assert sel2 is not None
    assert sel2.binding == pers_b

    # Revoking personal binding -> live request REFUSES before effect (never falls back to family).
    rt.environments.revoke_binding(pers_b)
    assert rt.environments.start_session(asha, bath.patch_id, job_id="r-sel-3") is not None
    req3 = Request(
        format="homie.request/1", request_id="r-sel-3", text="hello", language="en", held=True
    )
    assert rt.handle_request(bath, req3).status == "refused"


def test_har3_revoked_shopping_with_no_default(tmp_path: Path) -> None:
    """Revoking a configured non-default slot ('shopping') refuses the live request."""
    rt = _make_runtime(tmp_path, ["Done"])
    admin, _ = _pair(rt, HOME_A, approver=True, label="admin")
    bath, _ = _pair(rt, HOME_A, label="bathroom")
    fam_b = Binding(HOME_A, "", "dest.family")
    rt.environments.allow_binding(fam_b)
    _save_slot(rt, admin, "family", "dest.family", slot="shopping")
    rt.environments.revoke_binding(fam_b)
    req = Request(
        format="homie.request/1",
        request_id="r-shop-1",
        text="shampoo price",
        language="en",
        held=True,
    )
    assert rt.handle_request(bath, req).status == "refused"


def _make_recording_runtime(
    tmp_path: Path, script: list[list[tuple[str, str]] | str]
) -> tuple[HomieRuntime, FakeTools]:
    engine, tools = FakeEngine(), FakeTools()
    for target in ("demo", "acct.family", "acct.asha"):
        tools.targets[target] = f"http://{target}.local/mcp"
        tools.replies[(target, "find")] = f"price@{target}"
    engine.script = list(script)
    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path / "data",
        master_key=MASTER,
        bootstrap_home=HOME_A,
        engine=EngineSettings(kind="fake", config=JobConfig()),
    )
    links = EngineLinks(engine=engine, tools=tools, reviewed_tools={("demo", "find"): "looks"})
    rt = HomieRuntime(settings, store=FakeStore(), clock=FakeClock(1000.0), links=links)
    rt.registry.install(HOME_A, shop_item())
    rt.registry.switch_on(HOME_A, "demo.shop")
    rt.make_trial()
    return rt, tools


def test_har3_two_permitted_accounts_route_to_selected_target(tmp_path: Path) -> None:
    """Two permitted accounts route live tool calls to family vs personal selected targets."""
    rt, tools = _make_recording_runtime(
        tmp_path, [[(FIND, "shampoo")], "Done", [(FIND, "shampoo")], "Done"]
    )
    admin, _ = _pair(rt, HOME_A, approver=True, label="admin")
    asha, _ = _pair(rt, HOME_A, member="asha", label="asha")
    bath, _ = _pair(rt, HOME_A, label="bathroom")
    rt.front_door.set_ownership(HOME_A, bath.patch_id, ("asha",), personal=False)
    mem = rt.front_door.membership_of(HOME_A, asha.patch_id)
    rt.environments.allow_binding(Binding(HOME_A, "", "acct.family"))
    rt.environments.allow_binding(Binding(HOME_A, mem, "acct.asha"))
    _save_slot(rt, admin, "family", "acct.family", slot="demo")
    _save_slot(rt, asha, "personal", "acct.asha", slot="demo")

    req1 = Request(
        format="homie.request/1", request_id="r-t1", text="shampoo", language="en", held=True
    )
    assert rt.handle_request(bath, req1).status == "ask"
    ask1 = rt.waiting_approvals(admin)[0]
    yes1 = Approval.model_validate(ask1.model_dump() | {"decision": "yes"})
    assert rt.handle_approval(admin, yes1).status == "done"
    assert tools.calls[-1][0] == "acct.family"

    assert (
        rt.environments.start_session(asha, bath.patch_id, duration_s=60.0, job_id="r-t2")
        is not None
    )
    req2 = Request(
        format="homie.request/1", request_id="r-t2", text="shampoo", language="en", held=True
    )
    assert rt.handle_request(bath, req2).status == "ask"
    ask2 = rt.waiting_approvals(asha)[0]
    yes2 = Approval.model_validate(ask2.model_dump() | {"decision": "yes"})
    assert rt.handle_approval(asha, yes2).status == "done"
    assert tools.calls[-1][0] == "acct.asha"


def test_har3_revoked_after_ask_writes_nothing(tmp_path: Path) -> None:
    """Revoking a permitted binding after 'ask' refuses approval with zero tool calls."""
    rt, tools = _make_recording_runtime(tmp_path, [[(FIND, "shampoo")], "Done"])
    admin, _ = _pair(rt, HOME_A, approver=True, label="admin")
    bath, _ = _pair(rt, HOME_A, label="bathroom")
    fam_b = Binding(HOME_A, "", "acct.family")
    rt.environments.allow_binding(fam_b)
    _save_slot(rt, admin, "family", "acct.family", slot="demo")

    req = Request(
        format="homie.request/1", request_id="r-rev-1", text="shampoo", language="en", held=True
    )
    assert rt.handle_request(bath, req).status == "ask"
    assert tools.calls == []
    rt.environments.revoke_binding(fam_b)
    ask = rt.waiting_approvals(admin)[0]
    yes = Approval.model_validate(ask.model_dump() | {"decision": "yes"})
    assert rt.handle_approval(admin, yes).status == "refused"
    assert tools.calls == []

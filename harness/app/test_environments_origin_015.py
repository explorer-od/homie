"""Origin-patch binding tests across interleaving, revocation and restart (015 T05, R1/R5)."""

from pathlib import Path

import pytest

from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_preferences_1 import Preferences, PreferencesBindingsItem
from contracts.generated.homie_request_1 import Request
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
MASTER = "test-master-secret-015-t05-orig"


def _make_rt(
    tmp_path: Path,
    script: list[list[tuple[str, str]] | str],
    *,
    store: FakeStore | None = None,
) -> tuple[HomieRuntime, FakeTools, FakeStore]:
    st = store or FakeStore()
    engine, tools = FakeEngine(), FakeTools()
    for target in ("demo", "acct.family"):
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
    rt = HomieRuntime(settings, store=st, clock=FakeClock(1000.0), links=links)
    if not rt.registry.is_enabled(HOME_A, "demo.shop"):
        rt.registry.install(HOME_A, shop_item())
        rt.registry.switch_on(HOME_A, "demo.shop")
    if not rt.is_trial():
        rt.make_trial()
    return rt, tools, st


def _pair(rt: HomieRuntime, *, approver: bool = False, label: str = "p") -> VerifiedCaller:
    code = rt.front_door.issue_code(HOME_A, approver=approver)
    paired = rt.front_door.pair(
        Pair(format="homie.pair/1", code=code, label=label, parts=["screen"])
    )
    return rt.front_door.verify(paired.token)


def _save_family(rt: HomieRuntime, admin: VerifiedCaller, ref: str) -> Binding:
    binding = Binding(HOME_A, "", ref)
    rt.environments.allow_binding(binding)
    prefs = Preferences(
        format="homie.preferences/1",
        revision=0,
        bindings=[PreferencesBindingsItem(slot="demo", reference=ref)],
    )
    assert rt.environments.edit_settings(admin, "family", prefs) == "saved"
    return binding


def test_har3_interleaved_patch_preserves_origin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """When patch B speaks while patch A's job waits, approval still checks patch A's origin."""
    rt, tools, _ = _make_rt(tmp_path, [[(FIND, "shampoo")], "Done"])
    admin = _pair(rt, approver=True, label="admin")
    patch_a = _pair(rt, label="bath")
    patch_b = _pair(rt, label="kitchen")
    _save_family(rt, admin, "acct.family")

    req_a = Request(
        format="homie.request/1", request_id="r-a", text="shampoo", language="en", held=True
    )
    assert rt.handle_request(patch_a, req_a).status == "ask"
    assert rt.environments.check_patch_request(patch_b, "r-b", "en") is None

    checked: list[str] = []
    orig_check = rt.environments.check_patch_request

    def _spy(caller: VerifiedCaller, request_id: str, language: str) -> object:
        checked.append(caller.patch_id)
        return orig_check(caller, request_id, language)

    monkeypatch.setattr(rt.environments, "check_patch_request", _spy)
    ask = rt.waiting_approvals(admin)[0]
    yes = Approval.model_validate(ask.model_dump() | {"decision": "yes"})
    assert rt.handle_approval(admin, yes).status == "done"
    assert checked == [patch_a.patch_id]
    assert tools.calls[-1][0] == "acct.family"


def test_har3_revoked_origin_while_b_live(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Removing patch A while patch B is live refuses patch A's approval without checking B."""
    rt, tools, _ = _make_rt(tmp_path, [[(FIND, "shampoo")], "Done"])
    admin = _pair(rt, approver=True, label="admin")
    patch_a = _pair(rt, label="bath")
    patch_b = _pair(rt, label="kitchen")
    _save_family(rt, admin, "acct.family")

    req_a = Request(
        format="homie.request/1", request_id="r-a", text="shampoo", language="en", held=True
    )
    assert rt.handle_request(patch_a, req_a).status == "ask"
    assert rt.environments.check_patch_request(patch_b, "r-b", "en") is None
    rt.front_door.remove(HOME_A, patch_a.patch_id)

    checked: list[str] = []
    orig_check = rt.environments.check_patch_request

    def _spy(caller: VerifiedCaller, request_id: str, language: str) -> object:
        checked.append(caller.patch_id)
        return orig_check(caller, request_id, language)

    monkeypatch.setattr(rt.environments, "check_patch_request", _spy)
    ask = rt.waiting_approvals(admin)[0]
    yes = Approval.model_validate(ask.model_dump() | {"decision": "yes"})
    assert rt.handle_approval(admin, yes).status == "refused"
    assert checked == []
    assert tools.calls == []


def test_har3_restart_pending_origin(tmp_path: Path) -> None:
    """After restart with empty memory caches, approval recovers persisted origin and routes."""
    rt1, _tools1, store = _make_rt(tmp_path, [[(FIND, "shampoo")], "Done"])
    admin = _pair(rt1, approver=True, label="admin")
    patch_a = _pair(rt1, label="bath")
    fam_b = _save_family(rt1, admin, "acct.family")

    req_a = Request(
        format="homie.request/1", request_id="r-a", text="shampoo", language="en", held=True
    )
    assert rt1.handle_request(patch_a, req_a).status == "ask"
    ask = rt1.waiting_approvals(admin)[0]

    # Restart on the same encrypted store: origin patch is recovered from JobStore.
    rt2, tools2, _ = _make_rt(tmp_path, ["Done"], store=store)
    rt2.environments.allow_binding(fam_b)
    yes = Approval.model_validate(ask.model_dump() | {"decision": "yes"})
    assert rt2.handle_approval(admin, yes).status == "done"
    assert tools2.calls[-1][0] == "acct.family"

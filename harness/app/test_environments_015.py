"""Tests for authenticated environments, personal sessions and phone route edits (015 T05)."""

import asyncio
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_preferences_1 import Preferences, PreferencesBindingsItem
from harness.app.environments import EnvironmentService, ResolveOptions
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.front_door.door import VerifiedCaller
from harness.gate.environment import Binding
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.runner.job_types import JobConfig

HOME_A = "home-env-a"
MASTER = "test-master-secret-env-015-t05-01"
CAPPED_EXPIRY = 1030.0


def _make_env(tmp_path: Path) -> tuple[HomieRuntime, EnvironmentService, FakeClock]:
    (tmp_path / "data").mkdir(exist_ok=True)
    clock = FakeClock(1000.0)
    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path / "data",
        master_key=MASTER,
        bootstrap_home=HOME_A,
        engine=EngineSettings(kind="off", config=JobConfig()),
    )
    rt = HomieRuntime(settings, store=FakeStore(), clock=clock)
    return rt, EnvironmentService(rt.records, rt.front_door, clock), clock


def _pair(
    rt: HomieRuntime, home: str, *, approver: bool = False, member: str = "", label: str = "dev"
) -> tuple[VerifiedCaller, str]:
    code = rt.front_door.issue_code(home, approver=approver, member=member)
    paired = rt.front_door.pair(
        Pair(format="homie.pair/1", code=code, label=label, parts=["mic", "screen"]),
        source="127.0.0.1",
    )
    return rt.front_door.verify(paired.token, source="127.0.0.1"), paired.token


def _prefs(revision: int, *, slot: str = "shopping", ref: str = "list.family") -> Preferences:
    return Preferences(
        format="homie.preferences/1",
        revision=revision,
        language="en",
        bindings=[PreferencesBindingsItem(slot=slot, reference=ref)],
    )


def test_har3_admin_only_family_edits_and_reused_name_isolation(tmp_path: Path) -> None:
    """Admin edits family; members edit own scope; removing last phone isolates reused names."""
    rt, env, _clock = _make_env(tmp_path)
    admin, _ = _pair(rt, HOME_A, approver=True, label="admin-phone")
    asha, _ = _pair(rt, HOME_A, member="asha", label="asha-phone")
    patch, _ = _pair(rt, HOME_A, label="bath")

    assert env.edit_settings(asha, "family", _prefs(0, ref="list.fam")) == "forbidden"
    assert env.edit_settings(patch, "family", _prefs(0, ref="list.fam")) == "forbidden"
    assert env.edit_settings(admin, "family", _prefs(0, ref="list.fam")) == "saved"
    assert env.edit_settings(admin, "family", _prefs(0, ref="list.stale")) == "conflict"
    dup = Preferences(
        format="homie.preferences/1",
        revision=1,
        bindings=[
            PreferencesBindingsItem(slot="shopping", reference="a"),
            PreferencesBindingsItem(slot="shopping", reference="b"),
        ],
    )
    assert env.edit_settings(admin, "family", dup) == "invalid"
    assert env.edit_settings(asha, "personal", _prefs(0, ref="cart.asha-private")) == "saved"
    saved = env.read_settings(asha, "personal")
    assert saved is not None
    assert saved.bindings[0].reference == "cart.asha-private"
    rt.front_door.remove(HOME_A, asha.patch_id)
    assert env.read_settings(asha, "personal") is None
    assert env.edit_settings(asha, "personal", _prefs(1, ref="cart.revoked")) == "forbidden"
    new_asha, _ = _pair(rt, HOME_A, member="asha", label="asha-new-phone")
    fresh = env.read_settings(new_asha, "personal")
    assert fresh is not None
    assert fresh.bindings == []


def test_har3_settings_survive_pairing_again(tmp_path: Path) -> None:
    """Re-pairing a second phone for the same live member preserves their personal settings."""
    rt, env, _clock = _make_env(tmp_path)
    asha1, _ = _pair(rt, HOME_A, member="asha", label="asha-tab-1")
    assert env.edit_settings(asha1, "personal", _prefs(0, ref="cart.asha")) == "saved"
    # Browser reload pairs again while Asha's membership is still active.
    asha2, _ = _pair(rt, HOME_A, member="asha", label="asha-tab-2")
    loaded = env.read_settings(asha2, "personal")
    assert loaded is not None
    assert [b.reference for b in loaded.bindings] == ["cart.asha"]


def test_har3_one_job_signin_needs_a_job_id(tmp_path: Path) -> None:
    """One-job sign-in without a verified job_id is refused; Ravi's job never steals Asha's."""
    rt, env, _clock = _make_env(tmp_path)
    admin, _ = _pair(rt, HOME_A, approver=True, label="admin")
    asha, _ = _pair(rt, HOME_A, member="asha", label="asha")
    bath, _ = _pair(rt, HOME_A, label="bath")
    rt.front_door.set_ownership(HOME_A, bath.patch_id, ("asha",), personal=False)
    assert env.edit_settings(admin, "family", _prefs(0, ref="list.family")) == "saved"
    assert env.edit_settings(asha, "personal", _prefs(0, ref="cart.asha")) == "saved"
    mem = rt.front_door.membership_of(HOME_A, asha.patch_id)
    fam_b, asha_b = Binding(HOME_A, "", "list.family"), Binding(HOME_A, mem, "cart.asha")
    permitted = frozenset({fam_b, asha_b})

    assert env.start_session(asha, bath.patch_id) is None
    assert env.start_session(asha, bath.patch_id, job_id="   ") is None
    s_asha = env.start_session(asha, bath.patch_id, job_id="job-asha")
    assert s_asha is not None
    # Ravi's job resolves first -> stays family, does NOT consume or steal Asha's session!
    assert (
        env.resolve_binding(
            HOME_A, bath.patch_id, "shopping", ResolveOptions(permitted, job_id="job-ravi")
        ).source
        == "family"
    )
    # Asha's own job resolves -> personal!
    sel = env.resolve_binding(
        HOME_A, bath.patch_id, "shopping", ResolveOptions(permitted, job_id="job-asha")
    )
    assert sel.source == "personal"
    assert sel.binding == asha_b
    assert env.finish_job(HOME_A, bath.patch_id, "job-ravi") is False
    assert env.finish_job(HOME_A, bath.patch_id, "job-asha") is True
    assert (
        env.resolve_binding(
            HOME_A,
            bath.patch_id,
            "shopping",
            ResolveOptions(permitted, personal_job=True, job_id="job-asha"),
        ).source
        == "deny"
    )


def test_har3_timed_signin_does_not_serve_another_job(tmp_path: Path) -> None:
    """A timed sign-in serves only its bound job; other jobs on the same patch stay shared."""
    rt, env, clock = _make_env(tmp_path)
    admin, _ = _pair(rt, HOME_A, approver=True, label="admin")
    asha, _ = _pair(rt, HOME_A, member="asha", label="asha")
    ravi, _ = _pair(rt, HOME_A, member="ravi", label="ravi")
    bath, _ = _pair(rt, HOME_A, label="bath")
    rt.front_door.set_ownership(HOME_A, bath.patch_id, ("asha",), personal=False)
    assert env.edit_settings(admin, "family", _prefs(0, ref="list.family")) == "saved"
    assert env.edit_settings(asha, "personal", _prefs(0, ref="cart.asha")) == "saved"
    mem = rt.front_door.membership_of(HOME_A, asha.patch_id)
    fam_b, asha_b = Binding(HOME_A, "", "list.family"), Binding(HOME_A, mem, "cart.asha")
    permitted = frozenset({fam_b, asha_b})

    assert env.start_session(asha, bath.patch_id, duration_s=60.0) is None
    assert env.start_session(asha, bath.patch_id, duration_s=60.0, job_id="job-1") is not None
    assert (
        env.resolve_binding(
            HOME_A, bath.patch_id, "shopping", ResolveOptions(permitted, job_id="job-1")
        ).source
        == "personal"
    )
    assert (
        env.resolve_binding(
            HOME_A, bath.patch_id, "shopping", ResolveOptions(permitted, job_id="job-2")
        ).source
        == "family"
    )
    # Denied personal binding never falls back to family; unknown slot asks.
    assert (
        env.resolve_binding(
            HOME_A, bath.patch_id, "shopping", ResolveOptions(frozenset({fam_b}), job_id="job-1")
        ).source
        == "deny"
    )
    assert (
        env.resolve_binding(
            HOME_A, bath.patch_id, "music", ResolveOptions(permitted, job_id="job-1")
        ).source
        == "ask"
    )
    # Revocation and ineligible callers.
    assert env.start_session(ravi, bath.patch_id, job_id="job-r") is None
    bedside, _ = _pair(rt, HOME_A, label="bedside")
    rt.front_door.set_ownership(HOME_A, bedside.patch_id, ("ravi",), personal=True)
    assert env.start_session(ravi, bedside.patch_id, job_id="job-bed") is not None
    clock.advance(70.0)
    assert env.active_session(HOME_A, bath.patch_id, job_id="job-1") is None
    rt.front_door.remove(HOME_A, asha.patch_id)
    assert env.start_session(asha, bath.patch_id, job_id="job-3") is None


def test_har3_expired_reader_cannot_remove_new_session(tmp_path: Path) -> None:
    """An expired active_session check racing with a new start_session never deletes the new one."""
    (tmp_path / "data").mkdir(exist_ok=True)
    base_clock = FakeClock(1000.0)
    raced = {"fired": False}

    class _RacingClock(FakeClock):
        def now(self, *, deadline_s: float) -> float:
            val = base_clock.now(deadline_s=deadline_s)
            if raced["fired"]:
                raced["fired"] = False
                assert (
                    env.start_session(ravi, bath.patch_id, duration_s=60.0, job_id="job-old")
                    is not None
                )
            return val

    racing_clock = _RacingClock(1000.0)
    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path / "data",
        master_key=MASTER,
        bootstrap_home=HOME_A,
        engine=EngineSettings(kind="off", config=JobConfig()),
    )
    rt = HomieRuntime(settings, store=FakeStore(), clock=racing_clock)
    env = EnvironmentService(rt.records, rt.front_door, racing_clock)
    asha, _ = _pair(rt, HOME_A, member="asha", label="asha-phone")
    ravi, _ = _pair(rt, HOME_A, member="ravi", label="ravi-phone")
    bath, _ = _pair(rt, HOME_A, label="bathroom")
    rt.front_door.set_ownership(HOME_A, bath.patch_id, ("asha", "ravi"), personal=False)

    assert env.start_session(asha, bath.patch_id, duration_s=10.0, job_id="job-old") is not None
    base_clock.advance(20.0)
    raced["fired"] = True
    assert env.active_session(HOME_A, bath.patch_id, job_id="job-old") is None
    live = env.active_session(HOME_A, bath.patch_id, job_id="job-old")
    assert live is not None
    assert live.person == "ravi"


def test_har3_policy_caps_phone_duration(tmp_path: Path) -> None:
    """Household session_seconds policy caps phone session duration and denies after expiry."""
    rt, env, clock = _make_env(tmp_path)
    admin, _ = _pair(rt, HOME_A, approver=True, label="admin-phone")
    asha, _ = _pair(rt, HOME_A, member="asha", label="asha-phone")
    bath, _ = _pair(rt, HOME_A, label="bathroom")
    rt.front_door.set_ownership(HOME_A, bath.patch_id, ("asha",), personal=False)
    policy = Preferences(
        format="homie.preferences/1",
        revision=0,
        language="en",
        session_seconds=30,
        bindings=[PreferencesBindingsItem(slot="shopping", reference="list.family")],
    )
    assert env.edit_settings(admin, "family", policy) == "saved"
    assert env.edit_settings(asha, "personal", _prefs(0, ref="cart.asha")) == "saved"
    session = env.start_session(asha, bath.patch_id, duration_s=600.0, job_id="job-cap")
    assert session is not None
    assert session.expires_at == CAPPED_EXPIRY
    clock.advance(31.0)
    mem = rt.front_door.membership_of(HOME_A, asha.patch_id)
    permitted = frozenset({Binding(HOME_A, "", "list.family"), Binding(HOME_A, mem, "cart.asha")})
    assert (
        env.resolve_binding(
            HOME_A,
            bath.patch_id,
            "shopping",
            ResolveOptions(permitted, personal_job=True, job_id="job-cap"),
        ).source
        == "deny"
    )


def test_har3_phone_wire_route_edits_family_and_personal_settings(tmp_path: Path) -> None:
    """Real phone WS route accepts verified preferences edits and rejects member family edits."""
    rt, _env, _clock = _make_env(tmp_path)
    admin, admin_tok = _pair(rt, HOME_A, approver=True, label="admin")
    asha, asha_tok = _pair(rt, HOME_A, member="asha", label="asha")

    async def run() -> None:
        async with TestClient(TestServer(rt.web_app())) as client:
            async with client.ws_connect(
                "/ws", protocols=("homie.v1", f"homie.token.{asha_tok}")
            ) as ws_a:
                await ws_a.send_str(
                    Hello(format="homie.hello/1", working_parts=["screen"]).model_dump_json()
                )
                for _ in range(2):
                    await ws_a.receive_str()
                # Member trying to edit family scope -> refused.
                fam_edit = _prefs(0, ref="list.hack").model_dump() | {"scope": "family"}
                await ws_a.send_json(fam_edit)
                assert Answer.model_validate_json(await ws_a.receive_str()).status == "refused"
                # Member editing own personal scope -> done.
                pers_edit = _prefs(0, ref="cart.asha").model_dump() | {"scope": "personal"}
                await ws_a.send_json(pers_edit)
                assert Answer.model_validate_json(await ws_a.receive_str()).status == "done"
                for _ in range(2):
                    await ws_a.receive_str()
            async with client.ws_connect(
                "/ws", protocols=("homie.v1", f"homie.token.{admin_tok}")
            ) as ws_adm:
                await ws_adm.send_str(
                    Hello(format="homie.hello/1", working_parts=["screen"]).model_dump_json()
                )
                for _ in range(2):
                    await ws_adm.receive_str()
                fam_ok = _prefs(0, ref="list.family").model_dump() | {"scope": "family"}
                await ws_adm.send_json(fam_ok)
                assert Answer.model_validate_json(await ws_adm.receive_str()).status == "done"

    asyncio.run(run())
    saved_fam = rt.environments.read_settings(admin, "family")
    saved_pers = rt.environments.read_settings(asha, "personal")
    assert saved_fam is not None
    assert saved_fam.bindings[0].reference == "list.family"
    assert saved_pers is not None
    assert saved_pers.bindings[0].reference == "cart.asha"

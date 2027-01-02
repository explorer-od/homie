"""Tests for 019 R6 + 023 R3: emergency replies within 1s, zero engine calls, per-home bounds."""

import threading
import time
from pathlib import Path

import pytest

from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_preferences_1 import Preferences
from contracts.generated.homie_request_1 import Request
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.app.wiring import EngineLinks
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.engine import BurstResult, EnginePort, Goal, Perform
from harness.ports.errors import StorageError
from harness.ports.storage import FakeStore
from harness.runner.job_types import JobConfig

_EMERGENCY_MANIFEST = Path(__file__).resolve().parents[2] / "items/skills/emergency/item.json"
_LISTS_MANIFEST = Path(__file__).resolve().parents[2] / "items/skills/lists/item.json"
_ONE_SECOND = 1.0
_MAX_WORKERS = 2

_REAL_EMERGENCIES = (
    ("en", "Fire in the kitchen"),
    ("en", "The kitchen is on fire"),
    ("en", "There is a fire, what do I do?"),
    ("en", "Fire, call someone"),
    ("en", "Help, there is a fire and I don't know if anyone is inside"),
    ("hi", "रसोई में आग लग गई"),
    ("hi", "आग लगी है, कहाँ जाऊं"),
    ("hi", "आग लगी है, क्या करें"),
    ("hi", "गैस लीक हो रही है, क्या करूँ?"),
    ("mr", "स्वयंपाकघरात आग लागली"),
    ("mr", "आग लागली, फोन लाव"),
    ("mr", "आग लागली आहे, काय करावे"),
)

_NON_EMERGENCIES = (
    "The news said there was a fire",
    "fire stick remote is missing",
    "What if there is a fire?",
    "'आग लग गई' वाला गाना चलाओ",
    "अगर आग लग गई तो क्या करें",
    "इमरजेंसी लाइट खराब है",
    "आग लागली हे गाणे लाव",
    "जर आग लागली तर काय करावे",
)


class _CountingEngine(EnginePort):
    def __init__(self) -> None:
        self.calls = 0

    def burst(
        self, goal: Goal, perform: Perform, *, max_rounds: int, deadline_s: float
    ) -> BurstResult:
        del goal, perform, max_rounds, deadline_s
        self.calls += 1
        return BurstResult(status="finished", text="normal engine reply")


class _StallingStore(FakeStore):
    def __init__(self, *, mode: str) -> None:
        super().__init__()
        self.mode = mode
        self.trip = False

    def get_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> str | None:
        if self.trip and namespace == "preferences":
            if self.mode == "stall":
                time.sleep(2.0)
            else:
                raise StorageError("store unavailable")
        return super().get_kv(home_id, namespace, key, deadline_s=deadline_s)


def _req(req_id: str, text: str, *, lang: str = "en", conv: str = "") -> Request:
    return Request(
        format="homie.request/1",
        request_id=req_id,
        conversation_id=conv,
        text=text,
        language=lang,
        held=True,
    )


def _pair(
    rt: HomieRuntime,
    home: str,
    label: str,
    *,
    approver: bool = False,
    member: str = "",
) -> VerifiedCaller:
    parts = ["screen"] if (approver or member) else ["mic", "speaker"]
    code = rt.front_door.issue_code(home, approver=approver, member=member)
    tok = rt.front_door.pair(
        Pair(format="homie.pair/1", code=code, label=label, parts=parts), source=label
    ).token
    return rt.front_door.verify(tok, source=label)


def _boot(
    tmp_path: Path, store: FakeStore | None = None
) -> tuple[HomieRuntime, _CountingEngine, VerifiedCaller, VerifiedCaller, VerifiedCaller]:
    engine = _CountingEngine()
    rt = HomieRuntime(
        Settings(
            host="127.0.0.1",
            port=0,
            data_dir=tmp_path / "data",
            master_key="emergency-019-key",
            bootstrap_home="home-a",
            named_homes=("home-b",),
            engine=EngineSettings(kind="fake", config=JobConfig()),
        ),
        store=store or FakeStore(),
        clock=FakeClock(1_700_000_000.0),
        links=EngineLinks(engine=engine),
    )
    rt.make_trial()
    item = Item.model_validate_json(_EMERGENCY_MANIFEST.read_text(encoding="utf-8"))
    lists = Item.model_validate_json(_LISTS_MANIFEST.read_text(encoding="utf-8"))
    for home in ("home-a", "home-b"):
        rt.registry.install(home, lists)
        rt.registry.switch_on(home, lists.id)
        rt.registry.install(home, item)
        rt.registry.switch_on(home, item.id)
    admin = _pair(rt, "home-a", "admin-phone", approver=True)
    member = _pair(rt, "home-a", "asha-phone", member="asha")
    patch = _pair(rt, "home-a", "kitchen")
    return rt, engine, admin, member, patch


def test_app_019_emergency_number_setup_admin_only_and_real_calls_in_three_languages(
    tmp_path: Path,
) -> None:
    """019 R6 + 023 R3: admin-only write, family/personal override, EN/HI/MR pleas & questions."""
    rt, engine, admin, member, patch = _boot(tmp_path)
    p112 = Preferences(format="homie.preferences/1", revision=0, emergency_number="112")
    assert rt.environments.edit_settings(member, "family", p112) == "forbidden"
    assert rt.environments.edit_settings(member, "personal", p112) == "forbidden"

    a0 = rt.handle_request(patch, _req("e0", "Fire in the kitchen"))
    assert (a0.status, a0.spoken, engine.calls) == (
        "done",
        "Call your local emergency number now.",
        0,
    )

    assert rt.environments.edit_settings(admin, "family", p112) == "saved"
    for idx, (expected_lang, phrase) in enumerate(_REAL_EMERGENCIES):
        t0 = time.monotonic()
        # Request arrives marked English: reply still uses matched phrase's language (023 R3).
        ans = rt.handle_request(patch, _req(f"em-{idx}", phrase, lang="en"))
        assert time.monotonic() - t0 < _ONE_SECOND
        assert (ans.status, ans.language) == ("done", expected_lang), phrase
        assert "112" in ans.spoken, phrase

    # Personal environment override takes precedence over family number when session is active.
    assert rt.environments.start_session(admin, patch.patch_id, job_id="e3b", duration_s=300.0)
    assert rt.handle_request(patch, _req("e3b", "Fire in the kitchen")).spoken == "Call 112 now."
    p101 = Preferences(format="homie.preferences/1", revision=0, emergency_number="+91-101")
    assert rt.environments.edit_settings(admin, "personal", p101) == "saved"
    assert rt.environments.start_session(admin, patch.patch_id, job_id="e4", duration_s=300.0)
    assert rt.handle_request(patch, _req("e4", "Fire in the kitchen")).spoken == "Call +91-101 now."
    assert engine.calls == 0


def test_app_019_emergency_non_emergencies_invalid_stall_and_failure(tmp_path: Path) -> None:
    """019 R6: stories/news/songs/what-if ignored; invalid/stalled/failing reads <1s, 0 calls."""
    store = _StallingStore(mode="stall")
    rt, engine, admin, _member, patch = _boot(tmp_path, store=store)

    # Invalid number in setup counts as not set.
    for bad in ("not-a-phone", "12"):
        prefs = rt.environments.read_settings(admin, "family")
        assert prefs is not None
        assert (
            rt.environments.edit_settings(
                admin,
                "family",
                Preferences(
                    format="homie.preferences/1", revision=prefs.revision, emergency_number=bad
                ),
            )
            == "saved"
        )
        a_inv = rt.handle_request(patch, _req(f"inv-{bad}", "Fire in the kitchen"))
        assert (a_inv.status, a_inv.spoken, engine.calls) == (
            "done",
            "Call your local emergency number now.",
            0,
        )

    # Blank text does not trigger emergency.
    assert rt.handle_request(patch, _req("e-blank", "   ")).status == "unsupported"

    # Stories, news, songs, quotes, 'what if' and unrelated compounds do NOT trigger emergency.
    for idx, phrase in enumerate(_NON_EMERGENCIES):
        ans = rt.handle_request(patch, _req(f"non-{idx}", phrase))
        assert "emergency" not in ans.spoken.lower(), phrase
        assert "112" not in ans.spoken, phrase
    assert engine.calls == len(_NON_EMERGENCIES)

    # Stalled and failing settings reads finish within 1s with local emergency advice, 0 new calls.
    store.trip = True
    t0 = time.monotonic()
    a_stall = rt.handle_request(patch, _req("st1", "Fire in the kitchen"))
    assert time.monotonic() - t0 < _ONE_SECOND
    assert (a_stall.status, a_stall.spoken) == ("done", "Call your local emergency number now.")

    store.mode = "fail"
    t1 = time.monotonic()
    a_fail = rt.handle_request(patch, _req("fl1", "Fire in the kitchen"))
    assert time.monotonic() - t1 < _ONE_SECOND
    assert (a_fail.status, a_fail.spoken) == ("done", "Call your local emergency number now.")
    assert engine.calls == len(_NON_EMERGENCIES)


def test_app_019_emergency_per_home_isolation_and_ordinary_requests_while_hung(
    tmp_path: Path,
) -> None:
    """019 R6: hung home-a settings never block ordinary requests or home-b emergencies."""
    gate, blocked_a = threading.Event(), 0

    class _HomeAHungStore(FakeStore):
        def get_kv(
            self, home_id: str, namespace: str, key: str, *, deadline_s: float
        ) -> str | None:
            nonlocal blocked_a
            if home_id == "home-a" and namespace == "preferences" and not gate.is_set():
                blocked_a += 1
                gate.wait(timeout=5.0)
            return super().get_kv(home_id, namespace, key, deadline_s=deadline_s)

    rt, engine, admin_a, _member, patch_a = _boot(tmp_path, store=_HomeAHungStore())
    admin_b, patch_b = _pair(rt, "home-b", "admin-b", approver=True), _pair(rt, "home-b", "k-b")
    gate.set()
    p112 = Preferences(format="homie.preferences/1", revision=0, emergency_number="112")
    p999 = Preferences(format="homie.preferences/1", revision=0, emergency_number="999")
    assert rt.environments.edit_settings(admin_a, "family", p112) == "saved"
    assert rt.environments.edit_settings(admin_b, "family", p999) == "saved"
    assert rt.handle_request(patch_a, _req("w0", "Fire in the kitchen")).spoken == "Call 112 now."
    gate.clear()
    try:
        for i in range(4):
            t0 = time.monotonic()
            ans = rt.handle_request(patch_a, _req(f"hung-{i}", "Fire in the kitchen"))
            assert time.monotonic() - t0 < _ONE_SECOND
            assert (ans.status, ans.spoken) == ("done", "Call your local emergency number now.")
        assert blocked_a <= _MAX_WORKERS
        t_b = time.monotonic()
        ans_b = rt.handle_request(patch_b, _req("b-em", "Fire in the kitchen"))
        assert time.monotonic() - t_b < _ONE_SECOND
        assert (ans_b.status, ans_b.spoken) == ("done", "Call 999 now.")
        ans_ord = rt.handle_request(patch_a, _req("ord-1", "what time is it"))
        assert (ans_ord.status, ans_ord.spoken, engine.calls) == ("done", "normal engine reply", 1)
    finally:
        gate.set()
    time.sleep(0.05)
    assert (
        rt.handle_request(patch_a, _req("rec-1", "Fire in the kitchen")).spoken == "Call 112 now."
    )


def test_app_019_emergency_delayed_and_failing_registry_stay_under_one_second(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """019 R6: delayed/failing registry stays <1s on warm and cold caches with 0 engine calls."""
    rt, engine, admin_a, _member, patch_a = _boot(tmp_path)
    p112 = Preferences(format="homie.preferences/1", revision=0, emergency_number="112")
    assert rt.environments.edit_settings(admin_a, "family", p112) == "saved"
    assert rt.handle_request(patch_a, _req("w0", "Fire in the kitchen")).spoken == "Call 112 now."

    def _slow_offered(_home: str, _parts: tuple[str, ...]) -> list[Item]:
        time.sleep(1.5)
        return []

    monkeypatch.setattr(rt.registry, "offered_on", _slow_offered)
    t_warm = time.monotonic()
    a_warm = rt.handle_request(patch_a, _req("reg-warm", "Fire in the kitchen"))
    assert time.monotonic() - t_warm < _ONE_SECOND
    assert (a_warm.status, a_warm.spoken) == ("done", "Call 112 now.")

    patch_cold = _pair(rt, "home-b", "cold-k")
    t_cold = time.monotonic()
    a_cold = rt.handle_request(patch_cold, _req("reg-cold", "Fire in the kitchen"))
    assert time.monotonic() - t_cold < _ONE_SECOND
    assert a_cold.status == "failed"

    def _boom(_home: str, _parts: tuple[str, ...]) -> list[Item]:
        raise StorageError("reg down")

    monkeypatch.setattr(rt.registry, "offered_on", _boom)
    patch_err = _pair(rt, "home-b", "err-k")
    assert rt.handle_request(patch_err, _req("reg-err", "Fire in the kitchen")).status == "failed"
    rt.front_door.erase_home("home-a")
    assert engine.calls == 0


def test_app_019_emergency_rejects_embedded_quotations_and_negations(tmp_path: Path) -> None:
    """019 R6: embedded quotes and negations never trigger emergency; genuine control still does."""
    rt, engine, _admin, _member, patch = _boot(tmp_path)
    controls = (
        "The book says “the kitchen is on fire”",
        'The phrase "the kitchen is on fire" has five words',
        "The book says 'the kitchen is on fire'",
        "There is no medical emergency",
        "There is no fire here",
        "यहाँ कोई आग लग गई नहीं है",
        "इथे आग लागली नाही",
    )
    for idx, text in enumerate(controls):
        ans = rt.handle_request(patch, _req(f"neg-{idx}", text))
        assert "emergency" not in ans.spoken.lower(), text
    assert engine.calls == len(controls)
    real = rt.handle_request(patch, _req("neg-real", "The kitchen is on fire."))
    assert (real.status, real.spoken, engine.calls) == (
        "done",
        "Call your local emergency number now.",
        len(controls),
    )


def test_app_019_emergency_keeps_real_fire_with_no_one_and_curly_apostrophe(tmp_path: Path) -> None:
    """019 R6: 'no one' and curly apostrophes in contractions still trigger emergency advice."""
    rt, engine, _admin, _member, patch = _boot(tmp_path)
    for idx, text in enumerate(
        (
            "There is a fire and no one can get out",
            "Help, there is a fire and I don\u2019t know if anyone is inside",
            "Help, there\u2019s a fire in the kitchen",
        )
    ):
        ans = rt.handle_request(patch, _req(f"real-fire-{idx}", text))
        assert (ans.status, ans.spoken, engine.calls) == (
            "done",
            "Call your local emergency number now.",
            0,
        )


def test_app_019_emergency_ordinary_mentions_and_hi_mr_trapped_reports(tmp_path: Path) -> None:
    """019 R6: ordinary mentions/negations stay normal; HI/MR trapped fire reports still fire."""
    rt, engine, _admin, _member, patch = _boot(tmp_path)
    ordinary = (
        "I replaced the burglar alarm battery",
        "I am taking a medical emergency training course",
        "There isn\u2019t a gas leak",
    )
    for idx, text in enumerate(ordinary):
        ans = rt.handle_request(patch, _req(f"ord-em-{idx}", text))
        assert "emergency" not in ans.spoken.lower(), text
    assert engine.calls == len(ordinary)

    for idx, (lang, text) in enumerate(
        (
            ("hi", "आग लगी है और कोई निकल नहीं पा रहा है"),
            ("mr", "आग लागली आहे आणि कोणी बाहेर पडू शकत नाही"),
            ("en", "There is a gas leak in the kitchen"),
            ("en", "We have a medical emergency"),
        )
    ):
        ans = rt.handle_request(patch, _req(f"trap-{idx}", text, lang="en"))
        assert (ans.status, ans.language, engine.calls) == ("done", lang, len(ordinary)), text


def test_app_019_emergency_gas_leak_with_alarm_and_hindi_indirect_reports(tmp_path: Path) -> None:
    """019 R6: gas leak mentioning alarm still fires; Hindi indirect reports stay normal."""
    rt, engine, _admin, _member, patch = _boot(tmp_path)
    leak = rt.handle_request(
        patch, _req("gl-alarm", "There is a gas leak and the alarm is going off")
    )
    assert (leak.status, leak.spoken, engine.calls) == (
        "done",
        "Call your local emergency number now.",
        0,
    )
    indirect = (
        "मैंने सुना कि आग लग गई",
        "उसने कहा था कि आग लगी है",
    )
    for idx, text in enumerate(indirect):
        ans = rt.handle_request(patch, _req(f"hi-ind-{idx}", text))
        assert "emergency" not in ans.spoken.lower(), text
        assert "आपातकालीन" not in ans.spoken, text
    assert engine.calls == len(indirect)

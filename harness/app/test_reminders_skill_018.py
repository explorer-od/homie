"""Runtime tests: clock, validated timers, once-only due delivery, and notes (018 R5/R6)."""

import asyncio
import json
from pathlib import Path

import pytest
from aiohttp import ClientWebSocketResponse
from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.clock_actions import run_clock_action
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.front_door.door import VerifiedCaller
from harness.gate.gate import GateRequest, compute_payload_digest
from harness.ports.clock import FakeClock
from harness.runner.runner import RunInput, Runner

_KEY = "c" * 64
_MANIFEST = Path(__file__).resolve().parents[2] / "items" / "skills" / "reminders" / "item.json"


def _runtime(tmp_path: Path, clock: FakeClock) -> HomieRuntime:
    settings = Settings(
        data_dir=tmp_path / "data",
        master_key=_KEY,
        host="127.0.0.1",
        port=0,
        bootstrap_home="home-a",
        named_homes=("home-a", "home-b"),
    )
    return HomieRuntime(settings, clock=clock)


def _pair(rt: HomieRuntime, home_id: str, label: str, *, approver: bool = False) -> VerifiedCaller:
    code = rt.front_door.issue_code(home_id, approver=approver)
    parts = ["screen"] if approver else ["mic", "speaker"]
    pair = rt.front_door.pair(
        Pair(format="homie.pair/1", code=code, label=label, parts=parts),
        source=f"{home_id}-{label}",
    )
    return rt.front_door.verify(pair.token, source=f"{home_id}-{label}")


def _ask(rt: HomieRuntime, caller: VerifiedCaller, req_id: str, text: str) -> str:
    ans = rt.handle_request(
        caller,
        Request(format="homie.request/1", request_id=req_id, text=text, language="en", held=True),
    )
    return f"{ans.status}:{ans.spoken}"


def test_app_018_clock_validated_timers_once_only_delivery_and_two_home_isolation(
    tmp_path: Path,
) -> None:
    """018 R5/R6: Current time works, nonsense timers fail, valid timers fire once after restart."""
    clock = FakeClock(1_700_000_000.0)
    rt1 = _runtime(tmp_path, clock)
    item = Item.model_validate(json.loads(_MANIFEST.read_text(encoding="utf-8")))
    for home in ("home-a", "home-b"):
        rt1.registry.install(home, item)
        rt1.registry.switch_on(home, item.id)
    patch_a = _pair(rt1, "home-a", "nightstand")
    patch_b = _pair(rt1, "home-b", "kitchen")

    # Current time works from controlled ClockPort.
    now_ans = _ask(rt1, patch_a, "r0", "what time is it")
    assert now_ans.startswith("done:")
    assert "UTC" in now_ans

    # Invalid timer duration is refused honestly (never saved as a string!).
    bad_ans = _ask(rt1, patch_a, "r1", "set a timer for nonsense")
    assert bad_ans.startswith("failed:")
    assert "nonsense" not in _ask(rt1, patch_a, "r2", "show timers")

    # Valid timers + notes schedule and persist across SQLCipher restart.
    assert _ask(rt1, patch_a, "r3", "set a timer for 10 minutes pasta").startswith("done:")
    assert _ask(rt1, patch_a, "r4", "set a timer for 2 minutes tea").startswith("done:")
    assert _ask(rt1, patch_a, "r5", "take a note gate code is 4421").startswith("done:")
    assert _ask(rt1, patch_a, "r6", "cancel timer tea").startswith("done:")
    assert _ask(rt1, patch_a, "r7", "cancel timer nonexistent").startswith("failed:")

    # Restart runtime on the same encrypted store; advance 9 min -> no early delivery.
    clock.advance(540.0)
    rt2 = _runtime(tmp_path, clock)
    assert "pasta" in _ask(rt2, patch_a, "r8", "show timers")
    assert "tea" not in _ask(rt2, patch_a, "r9", "show timers")
    assert "pasta" not in _ask(rt2, patch_b, "r10", "show timers")
    assert "4421" not in _ask(rt2, patch_b, "r11", "show notes")
    assert rt2.scheduler.due("home-a") == ()

    # Advance 1 more minute -> pasta fires once, never twice, never in home-b.
    clock.advance(60.0)
    fired = rt2.scheduler.due("home-a")
    assert [s.label for s in fired] == ["pasta"]
    assert fired[0].late is False
    assert rt2.scheduler.due("home-a") == ()
    assert rt2.scheduler.due("home-b") == ()


def test_app_018_clock_action_fallbacks_cover_unwired_runner_and_unknown_action(
    tmp_path: Path,
) -> None:
    """Coverage: unknown clock action and unwired runner clock_actions fail cleanly."""
    clock = FakeClock(1_700_000_000.0)
    rt = _runtime(tmp_path, clock)
    item = Item.model_validate(json.loads(_MANIFEST.read_text(encoding="utf-8")))
    rt.registry.install("home-a", item)
    rt.registry.switch_on("home-a", item.id)

    unknown = run_clock_action(rt.scheduler, "clock.bogus", "home-a", "")
    assert unknown.status == "failed"
    assert unknown.reason == "unknown_clock_action"

    bare_runner = Runner(rt.records, rt.registry, clock)
    ability = next(a for a in item.abilities if a.action == "clock.now")
    digest = compute_payload_digest(item.id, ability.id)
    dec = rt.gate.decide(
        GateRequest(
            "home-a",
            ("mic",),
            item.id,
            ability.id,
            digest,
            clock.now(deadline_s=1.0),
            private=False,
            after_outside_text=False,
        )
    )
    res = bare_runner.run(
        dec, ability, RunInput("home-a", item.id, "req-unwired", digest, value="")
    )
    assert res.status == "failed"
    assert res.reason == "no_clock"


def _pair_token(rt: HomieRuntime, home: str, label: str, *, approver: bool = False) -> str:
    code = rt.front_door.issue_code(home, approver=approver)
    parts = ["screen"] if approver else ["mic", "speaker"]
    return rt.front_door.pair(
        Pair(format="homie.pair/1", code=code, label=label, parts=parts), source=f"{home}-{label}"
    ).token


async def _recv_or_none(ws: ClientWebSocketResponse) -> dict[str, object] | None:
    try:
        return dict(await ws.receive_json(timeout=0.2))
    except TimeoutError:
        return None


def test_app_018_running_server_delivers_due_timer_over_live_websocket_once(
    tmp_path: Path,
) -> None:
    """018 R5/CLK-1: Running HTTP/WS server pushes due reminder to originating patch once."""
    clock = FakeClock(1_700_000_000.0)
    rt1 = _runtime(tmp_path, clock)
    item = Item.model_validate(json.loads(_MANIFEST.read_text(encoding="utf-8")))
    rt1.registry.install("home-a", item)
    rt1.registry.switch_on("home-a", item.id)
    tok_a = _pair_token(rt1, "home-a", "nightstand")
    tok_other = _pair_token(rt1, "home-a", "kitchen")
    tok_admin = _pair_token(rt1, "home-a", "phone", approver=True)

    async def _run() -> None:
        req = {
            "format": "homie.request/1",
            "request_id": "ws-1",
            "text": "set a timer for 10 minutes pasta",
            "language": "en",
            "held": True,
        }
        hdr = {"Authorization": f"Bearer {tok_a}"}
        async with (
            TestClient(TestServer(rt1.web_app())) as client,
            client.ws_connect("/ws", headers=hdr) as ws,
        ):
            await ws.send_json(req)
            assert (await ws.receive_json(timeout=2.0))["status"] == "done"

        clock.advance(540.0)
        rt2 = _runtime(tmp_path, clock)
        caller_a = rt2.front_door.verify(tok_a, source="a")
        async with TestClient(TestServer(rt2.web_app())) as client:
            async with client.ws_connect("/ws", headers=hdr) as ws:
                # Initial hello on connect; before due time receives nothing.
                await ws.send_json({"format": "homie.hello/1", "working_parts": ["mic", "speaker"]})
                assert await _recv_or_none(ws) is None
                # Advance past due time while socket stays COMPLETELY IDLE (zero follow-up hello!).
                clock.advance(60.0)
                assert len(rt2.scheduler.pending_due("home-a", patch_id=caller_a.patch_id)) == 1
                msg = await ws.receive_json(timeout=2.0)
                assert msg["status"] == "done"
                assert "Reminder due: pasta." in msg["spoken"]
                # Only after send succeeds is it marked delivered (no duplicate on reconnect).
                assert await _recv_or_none(ws) is None
                assert rt2.scheduler.pending_due("home-a", patch_id=caller_a.patch_id) == ()
            for tok in (tok_other, tok_admin):
                async with client.ws_connect(
                    "/ws", headers={"Authorization": f"Bearer {tok}"}
                ) as ws:
                    await ws.send_json({"format": "homie.hello/1", "working_parts": ["screen"]})
                    msg = await _recv_or_none(ws)
                    assert msg is None or msg.get("format") != "homie.answer/1"
            async with client.ws_connect("/ws", headers=hdr) as ws:
                assert await _recv_or_none(ws) is None

    asyncio.run(_run())


def test_app_018_poller_recovers_after_temporary_store_read_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """018 R5: A transient storage read error never stops idle due-reminder delivery."""
    clock = FakeClock(1_700_000_000.0)
    rt = _runtime(tmp_path, clock)
    item = Item.model_validate(json.loads(_MANIFEST.read_text(encoding="utf-8")))
    rt.registry.install("home-a", item)
    rt.registry.switch_on("home-a", item.id)
    tok = _pair_token(rt, "home-a", "kitchen")
    assert (
        rt.handle_request(
            rt.front_door.verify(tok, source="a"),
            Request(
                format="homie.request/1",
                request_id="r-rec",
                text="set a timer for 1 minute tea",
                language="en",
                held=True,
            ),
        ).status
        == "done"
    )

    orig_get_kv = rt.records.get_kv
    failures = [True, True]

    def flaky_get_kv(home_id: str, namespace: str, key: str) -> str | None:
        if namespace == "clock" and failures:
            failures.pop()
            raise RuntimeError("transient store read failure")
        return orig_get_kv(home_id, namespace, key)

    monkeypatch.setattr(rt.records, "get_kv", flaky_get_kv)

    async def _run() -> None:
        hdr = {"Authorization": f"Bearer {tok}"}
        async with (
            TestClient(TestServer(rt.web_app())) as client,
            client.ws_connect("/ws", headers=hdr) as ws,
        ):
            await ws.send_json({"format": "homie.hello/1", "working_parts": ["mic", "speaker"]})
            assert await _recv_or_none(ws) is None
            clock.advance(60.0)
            # First two polls raise transient errors; poller survives and delivers on recovery.
            msg = await ws.receive_json(timeout=2.0)
            assert msg["status"] == "done"
            assert "Reminder due: tea." in msg["spoken"]

    asyncio.run(_run())


def test_app_018_due_reminder_delivers_during_active_request_stream(tmp_path: Path) -> None:
    """018 R5: A due reminder is delivered promptly even during 20 back-to-back active requests."""
    clock = FakeClock(1_700_000_000.0)
    rt = _runtime(tmp_path, clock)
    item = Item.model_validate(json.loads(_MANIFEST.read_text(encoding="utf-8")))
    rt.registry.install("home-a", item)
    rt.registry.switch_on("home-a", item.id)
    tok = _pair_token(rt, "home-a", "kitchen")

    async def _run() -> None:
        hdr = {"Authorization": f"Bearer {tok}"}
        async with (
            TestClient(TestServer(rt.web_app())) as client,
            client.ws_connect("/ws", headers=hdr) as ws,
        ):
            await ws.send_json(
                {
                    "format": "homie.request/1",
                    "request_id": "set-1",
                    "text": "set a timer for 1 minute milk",
                    "language": "en",
                    "held": True,
                }
            )
            assert (await ws.receive_json(timeout=2.0))["status"] == "done"
            clock.advance(60.0)
            # Queue 20 ordinary requests immediately with zero idle pause between them.
            for idx in range(20):
                await ws.send_json(
                    {
                        "format": "homie.request/1",
                        "request_id": f"time-{idx}",
                        "text": "what time is it",
                        "language": "en",
                        "held": True,
                    }
                )
            replies = [await ws.receive_json(timeout=2.0) for _ in range(21)]
            spoken = [str(r.get("spoken", "")) for r in replies]
            assert any("Reminder due: milk." in s for s in spoken)

    asyncio.run(_run())


def test_app_018_mic_only_patch_keeps_due_reminder_pending_until_output_restored(
    tmp_path: Path,
) -> None:
    """018 R5: A patch with no working speaker/screen keeps due reminders pending until recovery."""
    clock = FakeClock(1_700_000_000.0)
    rt = _runtime(tmp_path, clock)
    item = Item.model_validate(json.loads(_MANIFEST.read_text(encoding="utf-8")))
    rt.registry.install("home-a", item)
    rt.registry.switch_on("home-a", item.id)
    tok = _pair_token(rt, "home-a", "kitchen")
    caller = rt.front_door.verify(tok, source="a")

    async def _run() -> None:
        hdr = {"Authorization": f"Bearer {tok}"}
        async with (
            TestClient(TestServer(rt.web_app())) as client,
            client.ws_connect("/ws", headers=hdr) as ws,
        ):
            await ws.send_json(
                {
                    "format": "homie.request/1",
                    "request_id": "set-mic",
                    "text": "set a timer for 1 minute oven",
                    "language": "en",
                    "held": True,
                }
            )
            assert (await ws.receive_json(timeout=2.0))["status"] == "done"
            # Speaker breaks: patch announces microphone-only capability.
            await ws.send_json({"format": "homie.hello/1", "working_parts": ["mic"]})
            for _ in range(50):
                if rt.front_door.verify(tok, source="a").parts == ("mic",):
                    break
                await asyncio.sleep(0.01)
            clock.advance(60.0)
            assert await _recv_or_none(ws) is None
            assert len(rt.scheduler.pending_due("home-a", patch_id=caller.patch_id)) == 1
            # Speaker recovers: reminder is now delivered and marked done.
            await ws.send_json({"format": "homie.hello/1", "working_parts": ["mic", "speaker"]})
            msg = await ws.receive_json(timeout=2.0)
            assert msg["status"] == "done"
            assert "Reminder due: oven." in msg["spoken"]
            for _ in range(50):
                if not rt.scheduler.pending_due("home-a", patch_id=caller.patch_id):
                    break
                await asyncio.sleep(0.01)
            assert rt.scheduler.pending_due("home-a", patch_id=caller.patch_id) == ()

    asyncio.run(_run())

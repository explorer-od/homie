"""Tests for harness/app (APP-1, APP-2, HAR-3) and adapters/clock + adapters/web."""

import asyncio
import json
import runpy
from pathlib import Path
from typing import Any

import pytest
from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem, ItemAbilitiesItemPhrasesItem
from contracts.generated.homie_request_1 import Request
from harness.adapters.clock.system_clock import SystemClock
from harness.app import runtime as runtime_mod
from harness.app.runtime import HomieRuntime
from harness.app.settings import ConfigError, Settings, load_settings
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.contract_tests import run_clock_contract_tests
from harness.ports.errors import PortTimeoutError
from harness.ports.storage import FakeStore

HTTP_OK = 200
HTTP_BAD_REQUEST = 400
HTTP_UNAUTHORIZED = 401


def test_app1_wrong_setting_stops_start_and_names_it(tmp_path: Path) -> None:
    good = {
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": "8080",
        "HOMIE_DATA_DIR": str(tmp_path),
        "HOMIE_MASTER_KEY": "secret-key-for-tests",
        "HOMIE_MODE": "home",
    }
    loaded = load_settings(good)
    assert loaded.port == int(good["HOMIE_PORT"])
    assert loaded.mode == "home"

    bad_cases: list[tuple[dict[str, str], str]] = [
        ({k: v for k, v in good.items() if k != "HOMIE_MASTER_KEY"}, "HOMIE_MASTER_KEY"),
        ({k: v for k, v in good.items() if k != "HOMIE_DATA_DIR"}, "HOMIE_DATA_DIR"),
        ({**good, "HOMIE_PORT": "not-a-port"}, "HOMIE_PORT"),
        ({**good, "HOMIE_PORT": "70000"}, "HOMIE_PORT"),
        ({**good, "HOMIE_MODE": "mars"}, "HOMIE_MODE"),
        ({**good, "HOMIE_UNKNOWN": "1"}, "HOMIE_UNKNOWN"),
    ]
    for env, expected_name in bad_cases:
        with pytest.raises(ConfigError) as exc_info:
            load_settings(env)
        assert expected_name in str(exc_info.value)


def test_app2_stopping_finishes_in_flight_work(tmp_path: Path) -> None:
    run_clock_contract_tests(SystemClock)
    with pytest.raises(PortTimeoutError):
        SystemClock().now(deadline_s=0.0)

    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path,
        master_key="secret-key-for-tests",
    )
    runtime = HomieRuntime(settings)
    runtime.stop()
    assert runtime.stopped
    assert runtime.in_flight == 0


async def _exercise_live_server(runtime: HomieRuntime, code_a: str, code_b: str) -> None:
    server = TestServer(runtime.web_app())
    async with TestClient(server) as client:
        assert (await client.get("/health")).status == HTTP_OK
        assert (await client.post("/pair", json={"bad": True})).status == HTTP_BAD_REQUEST
        wrong = {"format": "homie.pair/1", "code": "WRONG-999", "label": "p", "parts": ["mic"]}
        assert (await client.post("/pair", json=wrong)).status == HTTP_UNAUTHORIZED

        pair_a = await client.post(
            "/pair",
            json={"format": "homie.pair/1", "code": code_a, "label": "p-a", "parts": ["mic"]},
        )
        pair_b = await client.post(
            "/pair",
            json={"format": "homie.pair/1", "code": code_b, "label": "p-b", "parts": ["light"]},
        )
        assert pair_a.status == HTTP_OK
        assert pair_b.status == HTTP_OK
        creds_a: dict[str, Any] = await pair_a.json()
        creds_b: dict[str, Any] = await pair_b.json()

        unauth = await client.get("/ws", headers={"Authorization": "Bearer wrong"})
        assert unauth.status == HTTP_UNAUTHORIZED

        hdr_a = {"Authorization": f"Bearer {creds_a['token']}"}
        async with client.ws_connect("/ws", headers=hdr_a) as ws_a:
            await ws_a.send_json(
                {
                    "format": "homie.hello/1",
                    "working_parts": ["mic", "light"],
                    "language": "en",
                }
            )
            await ws_a.send_json(
                {"format": "homie.request/1", "request_id": "req-a1", "text": "hi", "held": True}
            )
            reply_a = json.loads(await ws_a.receive_str())
            assert reply_a["format"] == "homie.answer/1"
            assert reply_a["request_id"] == "req-a1"
            assert reply_a["status"] == "unsupported"
            await ws_a.send_str("not-json")
            assert json.loads(await ws_a.receive_str())["status"] == "failed"

        hdr_b = {"Authorization": f"Bearer {creds_b['token']}"}
        async with client.ws_connect("/ws", headers=hdr_b) as ws_b:
            await ws_b.send_json(
                {"format": "homie.request/1", "request_id": "req-b1", "text": "hi", "held": True}
            )
            reply_b = json.loads(await ws_b.receive_str())
            assert reply_b["request_id"] == "req-b1"
            assert reply_b["status"] == "unsupported"


def test_har3_every_request_ends_with_one_answer(tmp_path: Path) -> None:
    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path,
        master_key="secret-key-for-tests",
    )

    def crashing_handler(_caller: VerifiedCaller, _req: Request) -> Answer:
        raise RuntimeError("boom")

    broken_rt = HomieRuntime(settings, handler=crashing_handler)
    caller = VerifiedCaller("home-a", "patch-1", "p1", ("mic",))
    req = Request(format="homie.request/1", request_id="r-err", text="hello", held=True)
    ans = broken_rt.handle_request(caller, req)
    assert ans.status == "failed"
    assert ans.request_id == "r-err"

    runtime = HomieRuntime(settings)
    code_a = runtime.front_door.issue_code("home-alpha")
    code_b = runtime.front_door.issue_code("home-beta")
    asyncio.run(_exercise_live_server(runtime, code_a, code_b))


def _demo_notes_item() -> Item:
    return Item(
        format="homie.item/1",
        id="demo.notes",
        kind="skill",
        version="1.0.0",
        title="Demo Notes",
        needs_parts=["mic"],
        collections=["notes"],
        abilities=[
            ItemAbilitiesItem(
                id="demo.notes.add",
                action="collection.add",
                collection="notes",
                dedupe=True,
                phrases=[
                    ItemAbilitiesItemPhrasesItem(
                        language="en",
                        pattern=r"^save (?P<entry>.+)$",
                        reply_done="Saved {entry}.",
                        reply_exists="{entry} already saved.",
                        reply_failed="Could not save.",
                    )
                ],
            ),
            ItemAbilitiesItem(
                id="demo.notes.list",
                action="collection.list",
                collection="notes",
                phrases=[
                    ItemAbilitiesItemPhrasesItem(
                        language="en", pattern=r"^list$", reply_done="Your notes."
                    )
                ],
            ),
            ItemAbilitiesItem(
                id="demo.notes.undo",
                action="collection.undo",
                collection="notes",
                phrases=[
                    ItemAbilitiesItemPhrasesItem(
                        language="en", pattern=r"^undo$", reply_done="Undone.", reply_failed="No."
                    )
                ],
            ),
        ],
    )


def test_har2_core_pipeline_is_generic_and_names_no_item(tmp_path: Path) -> None:
    store = FakeStore()
    clock = FakeClock(100.0)
    settings = Settings("127.0.0.1", 8080, tmp_path, "secret-key-for-tests")
    runtime = HomieRuntime(settings, store=store, clock=clock)
    item = _demo_notes_item()
    runtime.registry.install("home-a", item)
    runtime.registry.switch_on("home-a", item.id)
    caller = VerifiedCaller("home-a", "p1", "Patch", ("mic", "speaker", "screen", "light"))

    add_ans = runtime.handle_request(
        caller, Request(format="homie.request/1", request_id="r1", text="save alpha", held=True)
    )
    assert add_ans.status == "done"
    assert add_ans.spoken == "Saved alpha."
    dup_ans = runtime.handle_request(
        caller, Request(format="homie.request/1", request_id="r2", text="save alpha", held=True)
    )
    assert dup_ans.spoken == "alpha already saved."
    list_ans = runtime.handle_request(
        caller, Request(format="homie.request/1", request_id="r3", text="list", held=True)
    )
    assert list_ans.lines == ["alpha"]
    undo_ans = runtime.handle_request(
        caller, Request(format="homie.request/1", request_id="r4", text="undo", held=True)
    )
    assert undo_ans.status == "done"

    store.fail_full = True
    fail_ans = runtime.handle_request(
        caller, Request(format="homie.request/1", request_id="r5", text="save beta", held=True)
    )
    assert fail_ans.status == "failed"
    assert fail_ans.spoken == "Could not save."
    store.fail_full = False

    core_root = Path(__file__).resolve().parent.parent
    for path in core_root.rglob("*.py"):
        if path.name.startswith("test_") or "adapters" in path.parts:
            continue
        text = path.read_text(encoding="utf-8").lower()
        for forbidden in ("homie.lists", "shampoo", "shopping"):
            assert forbidden not in text, f"{path} mentions {forbidden}"


HTTP_TOO_MANY = 429
HTTP_UNAVAILABLE = 503


def test_app1_validates_data_dir_host_key_length_and_hides_master_key_repr(
    tmp_path: Path,
) -> None:
    good = {
        "HOMIE_DATA_DIR": str(tmp_path / "data"),
        "HOMIE_MASTER_KEY": "secret-key-for-tests-1234",
    }
    loaded = load_settings(good)
    assert loaded.host == "127.0.0.1"
    assert "secret-key-for-tests-1234" not in repr(loaded)

    blocker = tmp_path / "not-a-dir"
    blocker.write_text("file")
    bad_cases: list[tuple[dict[str, str], str]] = [
        ({**good, "HOMIE_DATA_DIR": str(blocker)}, "HOMIE_DATA_DIR"),
        ({**good, "HOMIE_HOST": "bad host name with spaces"}, "HOMIE_HOST"),
        ({**good, "HOMIE_MASTER_KEY": "short"}, "HOMIE_MASTER_KEY"),
    ]
    for env, expected_name in bad_cases:
        with pytest.raises(ConfigError) as exc_info:
            load_settings(env)
        assert expected_name in str(exc_info.value)


def test_app2_cli_issues_code_and_stop_rejects_new_work(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    served: list[tuple[str, int]] = []

    def fake_serve(_app: object, *, host: str, port: int) -> None:
        served.append((host, port))

    env = {
        "HOMIE_DATA_DIR": str(tmp_path / "cli-data"),
        "HOMIE_MASTER_KEY": "secret-key-for-tests-1234",
        "HOMIE_BOOTSTRAP_HOME": "home-alpha",
    }
    runtime_mod.run_cli([], env, serve=fake_serve)
    out = capsys.readouterr().out
    assert "PAIRING_CODE home=home-alpha code=PAIR-" in out
    assert served == [("127.0.0.1", 8080)]

    # Exercise python -m harness.app entrypoint without bootstrap_home.
    monkeypatch.setenv("HOMIE_DATA_DIR", str(tmp_path / "cli-data"))
    monkeypatch.setenv("HOMIE_MASTER_KEY", "secret-key-for-tests-1234")
    monkeypatch.delenv("HOMIE_BOOTSTRAP_HOME", raising=False)
    monkeypatch.setattr(runtime_mod.web, "run_app", fake_serve)
    monkeypatch.setattr("sys.argv", ["homie"])
    runpy.run_module("harness.app", run_name="__main__")
    assert served == [("127.0.0.1", 8080), ("127.0.0.1", 8080)]

    settings = load_settings(env)
    fake_store = FakeStore()
    runtime = HomieRuntime(settings, store=fake_store)
    fake_store.fail_timeout = True
    code = runtime.front_door.issue_code("home-alpha")

    async def _check_503() -> int:
        async with TestClient(TestServer(runtime.web_app())) as client:
            resp = await client.post(
                "/pair",
                json={"format": "homie.pair/1", "code": code, "label": "p", "parts": ["mic"]},
            )
            return resp.status

    assert asyncio.run(_check_503()) == HTTP_UNAVAILABLE

    runtime.stop()
    caller = VerifiedCaller("home-alpha", "p1", "p1", ("mic",))
    req = Request(format="homie.request/1", request_id="r-stop", text="hi", held=True)
    ans = runtime.handle_request(caller, req)
    assert ans.status == "failed"
    assert ans.request_id == "r-stop"


async def _run_interleaved_and_revocation(runtime: HomieRuntime, seen: list[str]) -> None:
    code_a = runtime.front_door.issue_code("home-alpha")
    code_b = runtime.front_door.issue_code("home-beta")
    server = TestServer(runtime.web_app())
    async with TestClient(server) as client:
        assert (await client.post("/pair", data="not-json")).status == HTTP_BAD_REQUEST
        creds_a: dict[str, Any] = await (
            await client.post(
                "/pair",
                json={"format": "homie.pair/1", "code": code_a, "label": "a", "parts": ["mic"]},
            )
        ).json()
        creds_b: dict[str, Any] = await (
            await client.post(
                "/pair",
                json={"format": "homie.pair/1", "code": code_b, "label": "b", "parts": ["mic"]},
            )
        ).json()
        for _ in range(3):
            bad = {"format": "homie.pair/1", "code": "BAD-0000", "label": "x", "parts": ["mic"]}
            assert (await client.post("/pair", json=bad)).status == HTTP_UNAUTHORIZED
        bad = {"format": "homie.pair/1", "code": "BAD-0001", "label": "x", "parts": ["mic"]}
        assert (await client.post("/pair", json=bad)).status == HTTP_TOO_MANY
        # A slowed source is refused even with the right code (DOR-5), and the code stays usable.
        code_c = runtime.front_door.issue_code("home-alpha")
        good_c = {"format": "homie.pair/1", "code": code_c, "label": "c", "parts": ["mic"]}
        assert (await client.post("/pair", json=good_c)).status == HTTP_TOO_MANY

        hdr_a = {"Authorization": f"Bearer {creds_a['token']}"}
        hdr_b = {"Authorization": f"Bearer {creds_b['token']}"}
        async with (
            client.ws_connect("/ws", headers=hdr_a) as ws_a,
            client.ws_connect("/ws", headers=hdr_b) as ws_b,
        ):
            # Interleave two homes and verify non-dict JSON payloads never drop the socket.
            await ws_a.send_str("[]")
            assert json.loads(await ws_a.receive_str())["status"] == "failed"
            await ws_a.send_json(
                {"format": "homie.request/1", "request_id": "r-a1", "text": "a", "held": True}
            )
            assert json.loads(await ws_a.receive_str())["shown"] == "home-alpha"
            await ws_b.send_json(
                {"format": "homie.request/1", "request_id": "r-b1", "text": "b", "held": True}
            )
            assert json.loads(await ws_b.receive_str())["shown"] == "home-beta"
            # Revoking home-alpha while connected must close its socket on the next message (DOR-3).
            assert runtime.front_door.remove("home-alpha", creds_a["patch_id"])
            await ws_a.send_json(
                {"format": "homie.request/1", "request_id": "r-a2", "text": "a", "held": True}
            )
            closed_msg = await ws_a.receive()
            assert closed_msg.type.name in {"CLOSE", "CLOSED", "CLOSING"}
            # Home-beta continues working unaffected.
            await ws_b.send_json(
                {"format": "homie.request/1", "request_id": "r-b2", "text": "b", "held": True}
            )
            assert json.loads(await ws_b.receive_str())["shown"] == "home-beta"
    assert seen == ["home-alpha", "home-beta", "home-beta"]


def test_har3_interleaved_two_homes_revocation_and_malformed_ws_messages(tmp_path: Path) -> None:
    seen: list[str] = []

    def recording_handler(caller: VerifiedCaller, req: Request) -> Answer:
        seen.append(caller.home_id)
        return Answer(
            format="homie.answer/1",
            request_id=req.request_id,
            status="done",
            shown=caller.home_id,
            signal="ok",
        )

    settings = Settings("127.0.0.1", 8080, tmp_path, "secret-key-for-tests-1234")
    runtime = HomieRuntime(settings, handler=recording_handler)
    asyncio.run(_run_interleaved_and_revocation(runtime, seen))


async def _send_bad_frames_then_good(runtime: HomieRuntime) -> list[dict[str, Any]]:
    code = runtime.front_door.issue_code("home-gamma")
    server = TestServer(runtime.web_app())
    async with TestClient(server) as client:
        creds: dict[str, Any] = await (
            await client.post(
                "/pair",
                json={"format": "homie.pair/1", "code": code, "label": "g", "parts": ["mic"]},
            )
        ).json()
        hdr = {"Authorization": f"Bearer {creds['token']}"}
        bad_frames = [
            json.dumps({"format": "homie.request/1", "request_id": "x" * 65, "text": "a"}),
            json.dumps({"format": "homie.request/1", "request_id": 7, "text": "a", "held": True}),
            json.dumps({"format": "homie.request/1", "request_id": None, "text": "a"}),
            json.dumps({"format": "homie.request/1", "request_id": "", "text": "a"}),
            json.dumps({"format": "homie.request/1", "text": "a", "held": True}),
            json.dumps({"format": "homie.hello/1", "request_id": "y" * 65, "language": 5}),
            json.dumps({"format": "homie.request/1", "request_id": "k" * 64, "text": ""}),
            '{"format": "homie.request/1", "request_id": ',
        ]
        received: list[dict[str, Any]] = []

        async def next_answer() -> dict[str, Any]:
            message = await ws.receive()
            assert message.type.name == "TEXT", f"connection broke: {message.type.name}"
            return json.loads(str(message.data))

        async with client.ws_connect("/ws", headers=hdr) as ws:
            for number, frame in enumerate(bad_frames):
                await ws.send_str(frame)
                received.append(await next_answer())
                good_id = f"good-{number}"
                await ws.send_json(
                    {"format": "homie.request/1", "request_id": good_id, "text": "a", "held": True}
                )
                received.append(await next_answer())
    return received


def test_har3_unusable_request_id_still_gets_one_valid_failure_answer(tmp_path: Path) -> None:
    def echo_handler(caller: VerifiedCaller, req: Request) -> Answer:
        return Answer(
            format="homie.answer/1",
            request_id=req.request_id,
            status="done",
            shown=caller.home_id,
            signal="ok",
        )

    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path,
        master_key="secret-key-for-tests-5678",
    )
    received = asyncio.run(_send_bad_frames_then_good(HomieRuntime(settings, handler=echo_handler)))
    failures = received[0::2]
    goods = received[1::2]
    expected_ids = ["invalid"] * 6 + ["k" * 64, "invalid"]
    assert len(failures) == len(expected_ids)
    for failure, expected_id in zip(failures, expected_ids, strict=True):
        answer = Answer.model_validate(failure)
        assert answer.status == "failed"
        assert answer.signal == "error"
        assert answer.request_id == expected_id
    for number, good in enumerate(goods):
        answer = Answer.model_validate(good)
        assert answer.status == "done"
        assert answer.request_id == f"good-{number}"
        assert answer.shown == "home-gamma"

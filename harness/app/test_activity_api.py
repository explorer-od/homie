"""Server wiring tests for GET /activity, admin-only POST /limits, and privacy logs (007 T04)."""

import asyncio
import json
from pathlib import Path
from typing import Any, cast

from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_pair_1 import Pair
from harness.adapters.web.http_server import WebCallbacks, build_web_app
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.app.wiring import EngineLinks
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.log import FakeLog
from harness.ports.storage import FakeStore
from harness.runner.ledger_limits import ModelRunRequest, ModelTurnResult

CLOCK_S = 1798718400.0  # 2026-12-31T12:00:00Z
HTTP_OK = 200
HTTP_BAD_REQUEST = 400
HTTP_UNAUTHORIZED = 401
HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404
HTTP_CONFLICT = 409


def _runtime(
    tmp_path: Path, store: FakeStore | None = None, log: FakeLog | None = None
) -> tuple[HomieRuntime, FakeStore, FakeLog]:
    backing = store or FakeStore()
    fake_log = log or FakeLog()
    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path,
        master_key="test-master-key-0007",
        bootstrap_home="home-a",
        named_homes=("home-a", "home-b"),
    )
    rt = HomieRuntime(
        settings, store=backing, clock=FakeClock(CLOCK_S), links=EngineLinks(log=fake_log)
    )
    return rt, backing, fake_log


async def _pair(client: TestClient[Any, Any], code: str, label: str) -> str:
    body = Pair(format="homie.pair/1", code=code, label=label, parts=["mic", "screen"]).model_dump()
    resp = await client.post("/pair", json=body)
    assert resp.status == HTTP_OK
    return str((await resp.json())["token"])


def _req(rid: str, max_cost: float, words: str = "", *, public: bool = False) -> ModelRunRequest:
    return ModelRunRequest(
        reservation_id=rid,
        timestamp=int(CLOCK_S),
        max_cost_inr=max_cost,
        words=words,
        public=public,
    )


def _turn(cost: float, summary: str = "Checked price", receiver: str = "Shop") -> ModelTurnResult:
    return ModelTurnResult(
        reply="ok", provider="gemini", measured_cost_inr=cost, summary=summary, receiver=receiver
    )


async def _check_privacy_and_isolation(rt: HomieRuntime, private_phrase: str) -> None:
    async with TestClient(TestServer(rt.web_app())) as client:
        tok_a_admin = await _pair(
            client, rt.front_door.issue_code("home-a", approver=True), "Admin A"
        )
        tok_a_ravi = await _pair(
            client, rt.front_door.issue_code("home-a", member="ravi"), "Ravi A"
        )
        tok_a_patch = await _pair(client, rt.front_door.issue_code("home-a"), "Bath A")
        tok_b_admin = await _pair(
            client, rt.front_door.issue_code("home-b", approver=True), "Admin B"
        )
        assert (await client.get("/activity")).status == HTTP_UNAUTHORIZED
        assert (
            await client.get("/activity", headers={"Authorization": f"Bearer {tok_a_patch}"})
        ).status == HTTP_FORBIDDEN
        assert (
            await client.get(
                "/activity?day=bad-day", headers={"Authorization": f"Bearer {tok_a_admin}"}
            )
        ).status == HTTP_BAD_REQUEST

        ravi_caller = rt.front_door.verify(tok_a_ravi, source="127.0.0.1")
        assert rt.activity.run_budgeted_model(
            ravi_caller,
            _req("res-priv", 15.0, private_phrase),
            lambda: _turn(12.0, summary=private_phrase, receiver=private_phrase),
        ).ran
        assert rt.activity.run_budgeted_model(
            ravi_caller,
            _req("res-pub", 5.0, "milk", public=True),
            lambda: _turn(2.0, summary="Shared check"),
        ).ran

        ravi_body = await (
            await client.get("/activity", headers={"Authorization": f"Bearer {tok_a_ravi}"})
        ).json()
        admin_body = await (
            await client.get("/activity", headers={"Authorization": f"Bearer {tok_a_admin}"})
        ).json()
        home_b_body = await (
            await client.get("/activity", headers={"Authorization": f"Bearer {tok_b_admin}"})
        ).json()
        assert ravi_body["entries"][0]["words"] == private_phrase
        assert private_phrase not in json.dumps(admin_body)
        assert admin_body["entries"][1]["summary"] == "Shared check"
        assert home_b_body["entries"] == []
        assert (await client.post("/limits", json={"revision": 0})).status == HTTP_UNAUTHORIZED
        assert (
            await client.post(
                "/limits",
                headers={"Authorization": f"Bearer {tok_a_ravi}"},
                json={"revision": 1, "daily_limit_inr": 100},
            )
        ).status == HTTP_FORBIDDEN


def test_app_t04_two_home_isolation_privacy_and_settled_cost_in_dev_log(tmp_path: Path) -> None:
    """R2/R6: Private phrase stays out of other members' responses and logs; settled cost logged."""
    rt, _, fake_log = _runtime(tmp_path)
    private_phrase = "buy-private-shampoo-42"
    asyncio.run(_check_privacy_and_isolation(rt, private_phrase))
    serialized = " ".join(str(dict(line)) for line in fake_log.lines)
    assert private_phrase not in serialized
    assert all(line["event"] != "?" for line in fake_log.lines)
    expected_settled = 12.0
    ended = [line for line in fake_log.lines if line["event"] == "engine.ended"]
    assert ended[0]["cost"] == expected_settled


def test_app_t04_limits_rejects_out_of_bounds_caller_day_and_unwired_routes(
    tmp_path: Path,
) -> None:
    """R1/R3: Rejects >100000 limits, caller-supplied past/future day, and unknown fields."""
    rt, _, _ = _runtime(tmp_path)

    async def scenario() -> None:
        async with TestClient(TestServer(rt.web_app())) as client:
            tok = await _pair(client, rt.front_door.issue_code("home-a", approver=True), "Admin")
            hdr = {"Authorization": f"Bearer {tok}"}
            assert (await client.post("/limits", headers=hdr, data="{bad")).status == (
                HTTP_BAD_REQUEST
            )
            for payload in (
                {"revision": 0, "spent_today_inr": 0},
                {"revision": 0, "day": "2026-12-30", "daily_limit_inr": 60},
                {"revision": 0, "day": "2027-01-02", "daily_limit_inr": 60},
                {"revision": 0, "daily_limit_inr": 100001},
                {"revision": 0, "daily_limit_inr": 10**400},
                {"revision": 0, "total_limit_inr": 1000001},
                {"revision": -1, "daily_limit_inr": 60},
                {"revision": True, "daily_limit_inr": 60},
                {"revision": 0},
                {"revision": 0, "daily_limit_inr": 60, "topup_today_inr": 20, "request_id": "m"},
                {"revision": 0, "topup_today_inr": 0, "request_id": "t0"},
                {"revision": 0, "topup_today_inr": 20, "request_id": "   "},
                {"revision": 0, "topup_today_inr": 200000, "request_id": "t-big"},
                {"revision": 0, "daily_limit_inr": -5},
                {"revision": 0, "daily_limit_inr": True},
                {"revision": 0, "total_limit_inr": "bad"},
            ):
                assert (await client.post("/limits", headers=hdr, json=payload)).status == (
                    HTTP_BAD_REQUEST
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
            assert (await client2.get("/activity")).status == HTTP_NOT_FOUND
            assert (await client2.post("/limits", json={})).status == HTTP_NOT_FOUND

    asyncio.run(scenario())


def test_app_t04_duplicate_topups_and_stale_revisions(tmp_path: Path) -> None:
    """R1/R3: Duplicate ₹20 top-up credits once; conflicting ID returns 400; stale revision 409."""
    rt, _, _ = _runtime(tmp_path)

    async def scenario() -> None:
        async with TestClient(TestServer(rt.web_app())) as client:
            tok = await _pair(client, rt.front_door.issue_code("home-a", approver=True), "Admin")
            hdr = {"Authorization": f"Bearer {tok}"}
            set_resp = await client.post(
                "/limits",
                headers=hdr,
                json={"revision": 0.0, "daily_limit_inr": 50, "total_limit_inr": 60},
            )
            assert set_resp.status == HTTP_OK
            assert (await set_resp.json())["revision"] == 1
            assert (
                await client.post(
                    "/limits", headers=hdr, json={"revision": 0, "daily_limit_inr": 99}
                )
            ).status == HTTP_CONFLICT

            t1 = await client.post(
                "/limits",
                headers=hdr,
                json={"revision": 1, "topup_today_inr": 20, "request_id": "top-1"},
            )
            t_dup = await client.post(
                "/limits",
                headers=hdr,
                json={"revision": 1, "topup_today_inr": 20, "request_id": "top-1"},
            )
            t_bad = await client.post(
                "/limits",
                headers=hdr,
                json={"revision": 1, "topup_today_inr": 30, "request_id": "top-1"},
            )
            t_stale = await client.post(
                "/limits",
                headers=hdr,
                json={"revision": 1, "topup_today_inr": 20, "request_id": "top-2"},
            )
            expected_topup = 20.0
            assert t1.status == HTTP_OK
            assert (await t1.json())["topup_today_inr"] == expected_topup
            assert t_dup.status == HTTP_OK
            assert (await t_dup.json())["topup_today_inr"] == expected_topup
            assert t_bad.status == HTTP_BAD_REQUEST
            assert t_stale.status == HTTP_CONFLICT

    asyncio.run(scenario())


async def _phase1_hit_daily_cap_and_topup(rt1: HomieRuntime) -> str:
    async with TestClient(TestServer(rt1.web_app())) as client:
        tok = await _pair(client, rt1.front_door.issue_code("home-a", approver=True), "Admin")
        hdr = {"Authorization": f"Bearer {tok}"}
        assert (
            await client.post(
                "/limits",
                headers=hdr,
                json={"revision": 0, "daily_limit_inr": 50, "total_limit_inr": 60},
            )
        ).status == HTTP_OK
        caller = rt1.front_door.verify(tok, source="127.0.0.1")
        assert rt1.activity.run_budgeted_model(caller, _req("r-1", 50.0), lambda: _turn(50.0)).ran
        assert (
            rt1.activity.run_budgeted_model(caller, _req("r-2", 5.0), lambda: _turn(5.0)).reason
            == "daily_limit"
        )
        rev = (await (await client.get("/activity", headers=hdr)).json())["revision"]
        assert (
            await client.post(
                "/limits",
                headers=hdr,
                json={"revision": rev, "topup_today_inr": 20, "request_id": "top-1"},
            )
        ).status == HTTP_OK
        return tok


def test_app_t04_daily_and_total_caps_persist_across_restart(tmp_path: Path) -> None:
    """R4: Reopened runtime preserves spend, top-ups, and enforces both daily and total caps."""
    rt1, store, _ = _runtime(tmp_path)
    tok_admin = asyncio.run(_phase1_hit_daily_cap_and_topup(rt1))
    rt2, _, _ = _runtime(tmp_path, store=store)

    async def phase2() -> None:
        async with TestClient(TestServer(rt2.web_app())) as client:
            hdr = {"Authorization": f"Bearer {tok_admin}"}
            snap = await (await client.get("/activity", headers=hdr)).json()
            expected_spent = 50.0
            expected_topup = 20.0
            assert snap["spent_today_inr"] == expected_spent
            assert snap["topup_today_inr"] == expected_topup
            caller = rt2.front_door.verify(tok_admin, source="127.0.0.1")
            assert (
                rt2.activity.run_budgeted_model(
                    caller, _req("r-tot", 15.0), lambda: _turn(15.0)
                ).reason
                == "total_limit"
            )
            assert rt2.activity.run_budgeted_model(
                caller, _req("r-10", 10.0), lambda: _turn(10.0)
            ).ran
            assert (
                rt2.activity.run_budgeted_model(
                    caller, _req("r-end", 1.0), lambda: _turn(1.0)
                ).reason
                == "total_limit"
            )
            cur_rev = (await (await client.get("/activity", headers=hdr)).json())["revision"]
            raised = await client.post(
                "/limits", headers=hdr, json={"revision": cur_rev, "total_limit_inr": 100}
            )
            assert raised.status == HTTP_OK
            assert (await raised.json())["daily_limit_inr"] == expected_spent

    asyncio.run(phase2())

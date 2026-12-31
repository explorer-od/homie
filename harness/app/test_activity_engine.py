"""Production engine limit gate tests through HomieRuntime (007 T04, R4)."""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.engine_settings import EngineSettings
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.app.wiring import EngineLinks
from harness.ports.clock import FakeClock
from harness.ports.engine import BurstResult, Goal, Outcome
from harness.ports.errors import PortError
from harness.ports.log import FakeLog
from harness.ports.storage import FakeStore
from harness.runner.job_types import JobConfig
from harness.runner.runner import receipt_for

ROOT = Path(__file__).resolve().parents[2]
CLOCK_S = 1798718400.0
HTTP_OK = 200


class _CountingEngine:
    """Counting EnginePort stub proving real spend settlement, cap stops, and crash booking."""

    ERRORS: tuple[type[PortError], ...] = ()

    def __init__(self, *, tokens: tuple[int, int] = (100, 50), fail_next: bool = False) -> None:
        self.calls = 0
        self._tokens = tokens
        self.fail_next = fail_next

    def burst(
        self,
        goal: Goal,
        perform: Callable[[str, str], Outcome],
        *,
        max_rounds: int,
        deadline_s: float,
    ) -> BurstResult:
        _ = (goal, perform, max_rounds, deadline_s)
        self.calls += 1
        if self.fail_next:
            self.fail_next = False
            raise TimeoutError("provider timed out after dispatch")
        return BurstResult("finished", "Engine reply", 1, self._tokens[0], self._tokens[1])


def _trial_runtime(
    tmp_path: Path,
    engine: _CountingEngine,
    *,
    price_in: float = 0.0,
    price_out: float = 0.0,
) -> HomieRuntime:
    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path,
        master_key="test-master-key-0007",
        bootstrap_home="home-a",
        named_homes=("home-a",),
        engine=EngineSettings(
            kind="fake",
            config=JobConfig(
                price_in_per_million=price_in,
                price_out_per_million=price_out,
                job_cost=50.0,
            ),
        ),
    )
    rt = HomieRuntime(
        settings,
        store=FakeStore(),
        clock=FakeClock(CLOCK_S),
        links=EngineLinks(log=FakeLog(), engine=engine),
    )
    rt.make_trial()
    lists_item = Item.model_validate_json((ROOT / "items/skills/lists/item.json").read_text())
    rt.registry.install("home-a", lists_item)
    rt.registry.switch_on("home-a", lists_item.id)
    return rt


async def _pair(client: TestClient[Any, Any], code: str, label: str) -> str:
    body = Pair(format="homie.pair/1", code=code, label=label, parts=["mic", "screen"]).model_dump()
    resp = await client.post("/pair", json=body)
    assert resp.status == HTTP_OK
    return str((await resp.json())["token"])


def test_app_t04_production_engine_stops_at_zero_limit_while_local_phrase_works(
    tmp_path: Path,
) -> None:
    """R4: Setting ₹0 via POST /limits stops real engine.burst while local phrases still work."""
    engine = _CountingEngine()
    rt = _trial_runtime(tmp_path, engine)

    async def scenario() -> None:
        async with TestClient(TestServer(rt.web_app())) as client:
            tok_admin = await _pair(
                client, rt.front_door.issue_code("home-a", approver=True), "Admin"
            )
            tok_patch = await _pair(client, rt.front_door.issue_code("home-a"), "Kitchen")
            hdr = {"Authorization": f"Bearer {tok_admin}"}
            assert (
                await client.post(
                    "/limits", headers=hdr, json={"revision": 0, "daily_limit_inr": 0}
                )
            ).status == HTTP_OK

            patch_caller = rt.front_door.verify(tok_patch, source="127.0.0.1")
            req_model = Request(
                format="homie.request/1", request_id="m-1", text="recommend mild shampoo", held=True
            )
            assert rt.handle_request(patch_caller, req_model).status == "refused"
            assert engine.calls == 0

            req_local = Request(
                format="homie.request/1", request_id="l-1", text="milk is over", held=True
            )
            assert rt.handle_request(patch_caller, req_local).status == "done"
            assert engine.calls == 0

            assert (
                await client.post(
                    "/limits", headers=hdr, json={"revision": 1, "daily_limit_inr": 50}
                )
            ).status == HTTP_OK
            req_model2 = Request(
                format="homie.request/1", request_id="m-2", text="recommend mild shampoo", held=True
            )
            assert rt.handle_request(patch_caller, req_model2).status == "done"
            assert engine.calls == 1
            snap = await (await client.get("/activity", headers=hdr)).json()
            assert [e["entry_id"] for e in snap["entries"]] == [
                receipt_for("home-a", patch_caller.patch_id, "m-2")
            ]

    asyncio.run(scenario())


def test_app_t04_production_engine_settles_real_cost_stops_overrun_and_dedups_replay(
    tmp_path: Path,
) -> None:
    """R2/R4/R7: Real burst cost updates ActivityLedger, blocks 3rd burst, and dedups replay."""
    engine = _CountingEngine(tokens=(1_000_000, 1_000_000))
    rt = _trial_runtime(tmp_path, engine, price_in=10.0, price_out=20.0)

    async def scenario() -> None:
        async with TestClient(TestServer(rt.web_app())) as client:
            tok_admin = await _pair(
                client, rt.front_door.issue_code("home-a", approver=True), "Admin"
            )
            tok_patch = await _pair(client, rt.front_door.issue_code("home-a"), "Kitchen")
            hdr = {"Authorization": f"Bearer {tok_admin}"}
            patch = rt.front_door.verify(tok_patch, source="127.0.0.1")

            r1 = Request(format="homie.request/1", request_id="paid-1", text="plan meal", held=True)
            r2 = Request(format="homie.request/1", request_id="paid-2", text="plan trip", held=True)
            r3 = Request(format="homie.request/1", request_id="paid-3", text="plan week", held=True)
            assert rt.handle_request(patch, r1).status == "done"
            assert rt.handle_request(patch, r2).status == "done"
            assert rt.handle_request(patch, r3).status == "refused"
            expected_calls = 2
            assert engine.calls == expected_calls

            # Replay of paid-1 makes zero extra model calls and adds no duplicate ledger entry.
            rt.handle_request(patch, r1)
            assert engine.calls == expected_calls
            snap = await (await client.get("/activity", headers=hdr)).json()
            expected_spent = 60.0
            assert snap["spent_today_inr"] == expected_spent
            assert snap["limit_reached"] is True
            assert [e["entry_id"] for e in snap["entries"]] == [
                receipt_for("home-a", patch.patch_id, "paid-1"),
                receipt_for("home-a", patch.patch_id, "paid-2"),
            ]

    asyncio.run(scenario())


def test_app_t04_post_dispatch_timeout_books_worst_case_cost_with_total_limit(
    tmp_path: Path,
) -> None:
    """R7: TimeoutError after engine dispatch books worst-case estimated cost."""
    engine = _CountingEngine(fail_next=True)
    rt = _trial_runtime(tmp_path, engine)

    async def scenario() -> None:
        async with TestClient(TestServer(rt.web_app())) as client:
            tok_admin = await _pair(
                client, rt.front_door.issue_code("home-a", approver=True), "Admin"
            )
            tok_patch = await _pair(client, rt.front_door.issue_code("home-a"), "Kitchen")
            hdr = {"Authorization": f"Bearer {tok_admin}"}
            assert (
                await client.post(
                    "/limits", headers=hdr, json={"revision": 0, "total_limit_inr": 100}
                )
            ).status == HTTP_OK
            patch = rt.front_door.verify(tok_patch, source="127.0.0.1")
            req = Request(format="homie.request/1", request_id="crash-1", text="plan", held=True)
            assert rt.handle_request(patch, req).status == "failed"
            snap = await (await client.get("/activity", headers=hdr)).json()
            expected_bound = 50.0
            assert snap["spent_today_inr"] == expected_bound
            assert snap["entries"][0]["entry_id"] == receipt_for(
                "home-a", patch.patch_id, "crash-1"
            )
            assert snap["entries"][0]["estimated"] is True

    asyncio.run(scenario())


def test_app_t04_cross_patch_same_request_id_cannot_bypass_zero_limit(
    tmp_path: Path,
) -> None:
    """R4: A second patch reusing request_id cannot bypass a ₹0 spending cap via already_settled."""
    engine = _CountingEngine(tokens=(1_000_000, 1_000_000))
    rt = _trial_runtime(tmp_path, engine, price_in=10.0, price_out=20.0)

    async def scenario() -> None:
        async with TestClient(TestServer(rt.web_app())) as client:
            tok_admin = await _pair(
                client, rt.front_door.issue_code("home-a", approver=True), "Admin"
            )
            tok_k = await _pair(client, rt.front_door.issue_code("home-a"), "Kitchen")
            tok_b = await _pair(client, rt.front_door.issue_code("home-a"), "Bedroom")
            hdr = {"Authorization": f"Bearer {tok_admin}"}
            kitchen = rt.front_door.verify(tok_k, source="127.0.0.1")
            bedroom = rt.front_door.verify(tok_b, source="127.0.0.1")

            req = Request(format="homie.request/1", request_id="r1", text="plan dinner", held=True)
            assert rt.handle_request(kitchen, req).status == "done"
            assert engine.calls == 1
            snap1 = await (await client.get("/activity", headers=hdr)).json()
            assert (
                await client.post(
                    "/limits",
                    headers=hdr,
                    json={"revision": snap1["revision"], "daily_limit_inr": 0},
                )
            ).status == HTTP_OK
            assert rt.handle_request(bedroom, req).status == "refused"
            assert engine.calls == 1

    asyncio.run(scenario())

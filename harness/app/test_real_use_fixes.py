"""Real-use household bug regressions (A1, A6, A8, B3 from homie-real-use-findings.md)."""

import asyncio
from http import HTTPStatus
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.answers import job_answer, undo_answer
from harness.app.test_engine import ADD, FIND, Trial
from harness.app.test_engine_support import HOME
from harness.delivery.clarify import is_cancel_reply
from harness.runner.job_record import Step
from harness.runner.job_types import JobOutcome


def test_adp2_a1_connected_room_receives_approved_answer_without_reconnecting(
    tmp_path: Path,
) -> None:
    """A1: A room staying connected over WebSocket gets the final answer after phone approval."""
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "soap")], "Soap costs Rs 35."]
    door = trial.runtime.front_door
    p_code = door.issue_code(HOME, approver=False)
    ph_code = door.issue_code(HOME, approver=True)
    p_tok = door.pair(
        Pair(format="homie.pair/1", code=p_code, label="fridge", parts=["mic", "screen"])
    ).token
    ph_tok = door.pair(
        Pair(format="homie.pair/1", code=ph_code, label="phone", parts=["screen"])
    ).token

    async def run() -> None:
        async with TestClient(TestServer(trial.runtime.web_app())) as client:
            p_hdr = {"Authorization": f"Bearer {p_tok}"}
            ph_hdr = {"Authorization": f"Bearer {ph_tok}"}
            async with (
                client.ws_connect("/ws", headers=p_hdr) as room_ws,
                client.ws_connect("/ws", headers=ph_hdr) as phone_ws,
            ):
                await room_ws.send_str(
                    Hello(format="homie.hello/1", working_parts=["mic", "screen"]).model_dump_json()
                )
                await phone_ws.send_str(
                    Hello(format="homie.hello/1", working_parts=["screen"]).model_dump_json()
                )
                req = Request(
                    format="homie.request/1", request_id="r-a1", text="price of soap", held=True
                )
                await room_ws.send_str(req.model_dump_json())
                waiting = Answer.model_validate_json(await room_ws.receive_str())
                assert waiting.status == "ask"
                assert waiting.waiting is True

                raw = await phone_ws.receive_str()
                while '"homie.preferences/1"' in raw:
                    raw = await phone_ws.receive_str()
                card = Approval.model_validate_json(raw)
                decided = card.model_copy(update={"decision": "yes"})
                await phone_ws.send_str(decided.model_dump_json())
                _phone_reply = Answer.model_validate_json(await phone_ws.receive_str())

                # Room stays connected and must receive the approved final answer live.
                final = Answer.model_validate_json(
                    await asyncio.wait_for(room_ws.receive_str(), timeout=2.0)
                )
                assert final.request_id == "r-a1"
                assert final.status == "done"
                assert "Rs 35" in (final.shown or final.spoken)

    asyncio.run(run())


def test_app1_a6_timeout_after_completed_step_reports_partial_work() -> None:
    """A6: A job failing after a completed change never claims total failure."""
    step = Step(
        item_id="homie.lists",
        ability_id="homie.lists.add",
        value="eggs",
        status="done",
        changes=True,
        receipt_id="rcpt-1",
    )
    outcome = JobOutcome(
        job_id="j-1",
        status="failed",
        text="",
        steps=(step,),
        language="en",
        patch_id="p-1",
    )
    ans = job_answer(outcome, "r-a6")
    assert ans.status == "failed"
    assert ans.shown != "I couldn't work that out."
    assert "completed" in ans.shown.lower()
    assert any("eggs" in line for line in ans.lines)


def test_app1_a8_repeated_undo_reports_nothing_to_undo(tmp_path: Path) -> None:
    """A8: Calling undo twice after one addition reports 'Nothing to undo.' on the second try."""
    trial = Trial(tmp_path)
    trial.engine.script = [[(ADD, "eggs")], "Added eggs."]
    assert trial.say("add eggs").status == "done"
    first = trial.say("undo")
    assert first.status == "done"
    assert first.shown == "Undone."
    second = trial.say("undo")
    assert second.status == "done"
    assert second.shown == "Nothing to undo."
    kept = undo_answer(
        Request(format="homie.request/1", request_id="r-kept", text="undo", held=True),
        ["demo.shop.add"],
        undone=0,
    )
    assert (kept.status, kept.shown) == ("failed", "I couldn't undo all of it.")


def test_del1_b3_multiword_never_mind_cancels_clarification() -> None:
    """B3: Two-word 'never mind' and 'forget it' cancel an open clarification."""
    assert is_cancel_reply("never mind") is True
    assert is_cancel_reply("Never mind, thanks") is True
    assert is_cancel_reply("forget it") is True


def test_del1_b3_drop_items_and_forget_items_do_not_cancel() -> None:
    """Valid replies containing 'drop items' or 'forget items' must not trigger cancellation."""
    assert is_cancel_reply("drop items") is False
    assert is_cancel_reply("forget items") is False
    assert is_cancel_reply("drop it") is True


def test_adp2_a3_session_endpoint_returns_200_for_valid_and_401_after_revocation(
    tmp_path: Path,
) -> None:
    """GET /session returns 200 for a valid paired phone and 401 immediately after revocation."""
    trial = Trial(tmp_path)
    door = trial.runtime.front_door
    code = door.issue_code(HOME, approver=True)
    paired = door.pair(Pair(format="homie.pair/1", code=code, label="phone", parts=["screen"]))

    async def run() -> None:
        async with TestClient(TestServer(trial.runtime.web_app())) as client:
            hdr = {"Authorization": f"Bearer {paired.token}"}
            ok = await client.get("/session", headers=hdr)
            assert ok.status == HTTPStatus.OK
            door.remove(HOME, paired.patch_id)
            revoked = await client.get("/session", headers=hdr)
            assert revoked.status == HTTPStatus.UNAUTHORIZED

    asyncio.run(run())

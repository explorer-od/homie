"""Tests that no two messages ever share a trace, whatever a patch calls them (HAR-3)."""

import asyncio
import json
from dataclasses import replace
from pathlib import Path

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_pair_1 import Pair
from harness.adapters.file_log.file_log import read_log
from harness.app.test_engine_support import FIND, HOME, Trial
from harness.app.test_request_log_support import House, make_house
from harness.ports.log import Value

REQUEST = {"format": "homie.request/1", "request_id": "same", "text": "note salt", "held": True}
APPROVAL = {
    "format": "homie.approval/1",
    "approval_id": "same",
    "job_id": "job-1",
    "title": "A question",
    "details": "salt",
    "undoable": False,
    "expires_at": 1,
    "decision": "yes",
}


async def _talk(house: House, messages: list[str]) -> None:
    """One patch sends each message over one line, and waits for each answer."""
    code = house.runtime.front_door.issue_code("home-b")
    pair = {"format": "homie.pair/1", "code": code, "label": "a", "parts": ["mic", "screen"]}
    async with TestClient(TestServer(house.runtime.web_app())) as client:
        key = (await (await client.post("/pair", json=pair)).json())["token"]
        async with client.ws_connect("/ws", headers={"Authorization": f"Bearer {key}"}) as ws:
            for message in messages:
                await ws.send_str(message)
                assert (await ws.receive()).type is aiohttp.WSMsgType.TEXT
        await asyncio.sleep(0.05)  # the last answer is noted as sent


def _by_trace(house: House) -> list[list[Value]]:
    """The events of each trace, in the order the traces began."""
    found: dict[Value, list[Value]] = {}
    for line in house.log.lines:
        if line["trace"]:
            found.setdefault(line["trace"], []).append(line["event"])
    return list(found.values())


def _told(tmp_path: Path, messages: list[str]) -> list[list[Value]]:
    house = make_house(tmp_path)
    house.log.lines.clear()
    asyncio.run(_talk(house, messages))
    return _by_trace(house)


def test_har3_messages_nobody_can_read_have_a_trace_each(tmp_path: Path) -> None:
    unfit = [json.dumps({**REQUEST, "request_id": name}) for name in ("", "x" * 65)]
    told = _told(tmp_path, ["{bad1", "{bad2", "{bad1", *unfit])
    assert told == [["message.failed", "answer.sent"]] * 5


def test_har3_a_request_and_a_yes_with_the_same_id_have_a_trace_each(tmp_path: Path) -> None:
    unread = {"format": "homie.approval/1", "approval_id": "same"}
    told = _told(tmp_path, [json.dumps(said) for said in (REQUEST, APPROVAL, unread)])
    assert [events[0] for events in told] == ["request.arrived"] * 2
    assert told[0][-2:] == ["request.answered", "answer.sent"]
    # A yes that can't be read is told with the one it names.
    assert told[1][1:] == ["request.answered", "answer.sent", "message.failed", "answer.sent"]


def test_har3_a_message_with_a_part_missing_keeps_the_trace_of_its_id(tmp_path: Path) -> None:
    broken = {name: value for name, value in REQUEST.items() if name != "text"}
    told = _told(tmp_path, [json.dumps(broken), json.dumps(REQUEST)])
    assert [events[:2] for events in told] == [["message.failed", "answer.sent"]]


def test_har3_the_same_id_from_two_homes_or_two_patches_has_a_trace_each(tmp_path: Path) -> None:
    house = make_house(tmp_path)
    callers = (
        house.kitchen,
        replace(house.kitchen, home_id="home-b"),
        replace(house.kitchen, patch_id=house.study.patch_id),
    )
    house.log.lines.clear()
    for caller in callers:
        house.say(caller, "sing", "same")
    assert _by_trace(house) == [["request.arrived", "request.understood", "request.answered"]] * 3


def test_har3_a_question_that_never_reached_the_phone_has_the_trace_of_its_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "salt")], "It costs Rs 120."]
    trial.say("what does salt cost there")
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    door = trial.runtime.web_door

    async def gone(*_args: object) -> None:
        raise ConnectionResetError

    async def hello() -> None:
        code = trial.runtime.front_door.issue_code(HOME, approver=True)
        pair = Pair(format="homie.pair/1", code=code, label="phone", parts=["screen"])
        _phone, key = door.pair(pair, "10.0.0.5")
        line = {"Authorization": f"Bearer {key}"}
        async with TestClient(TestServer(trial.runtime.web_app())) as client:
            ws = await client.ws_connect("/ws", headers=line)
            monkeypatch.setattr(web.WebSocketResponse, "send_str", gone)
            await ws.send_str(json.dumps({"format": "homie.hello/1", "working_parts": ["screen"]}))
            await ws.receive()
        phone = trial.runtime.front_door.verify(key)
        trial.runtime.handle_approval(phone, asked.model_copy(update={"decision": "no"}))

    asyncio.run(hello())
    trial.runtime.log.flush(deadline_s=5.0)
    lines = list(read_log(tmp_path / "logs"))
    [lost] = [line for line in lines if line["event"] == "answer.lost"]
    [answered] = [line for line in lines if line.get("kind") == "approval"]
    assert lost["trace"] == answered["trace"]


def test_har3_an_answer_that_was_kept_goes_out_under_the_trace_of_its_request(
    tmp_path: Path,
) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "salt")], "It costs Rs 120."]
    door = trial.runtime.front_door
    pair = Pair(format="homie.pair/1", code=door.issue_code(HOME), label="a", parts=["screen"])
    key = door.pair(pair).token
    request = trial.request("what does salt cost there")
    trial.runtime.handle_request(door.verify(key), request)
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    trial.runtime.handle_approval(trial.phone, asked.model_copy(update={"decision": "yes"}))

    async def hello() -> None:
        line = {"Authorization": f"Bearer {key}"}
        async with TestClient(TestServer(trial.runtime.web_app())) as client:
            async with client.ws_connect("/ws", headers=line) as ws:
                hello = {"format": "homie.hello/1", "working_parts": ["screen"]}
                await ws.send_str(json.dumps(hello))
                assert json.loads(await ws.receive_str())["request_id"] == request.request_id
            await asyncio.sleep(0.05)  # it is noted as sent

    asyncio.run(hello())
    trial.runtime.log.flush(deadline_s=5.0)
    lines = list(read_log(tmp_path / "logs"))
    [sent] = [line for line in lines if line["event"] == "answer.sent"]
    assert sent["trace"] == lines[0]["trace"]
    assert lines[0]["event"] == "request.arrived"

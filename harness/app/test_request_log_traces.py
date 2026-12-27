"""Tests that no two messages ever share a trace, whatever a patch calls them (HAR-3)."""

import asyncio
import json
from pathlib import Path

import aiohttp
from aiohttp.test_utils import TestClient, TestServer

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

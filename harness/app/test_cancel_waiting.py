"""Saying "never mind" in the room closes the question on the phone (015 T10, 015 R5)."""

import asyncio
import time
from contextlib import suppress
from pathlib import Path

import pytest
from aiohttp import ClientWebSocketResponse, web
from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_preferences_1 import Preferences
from harness.app.cancel_words import is_cancel_request
from harness.app.test_engine_support import FIND, HOME, Trial
from harness.front_door.door import VerifiedCaller

ADD = "homie.lists.add"


@pytest.mark.parametrize(
    "text",
    [
        "never mind",
        "Never mind, thanks!",
        "Nevermind.",
        "please cancel that",
        "cancel",
        "forget it",
        "stop",
        "no",
        "रहने दो",
        "रद्द करो",
        "नहीं",
        "राहू दे",
        "नको",
    ],
)
def test_har3_the_whole_sentence_must_mean_cancel(text: str) -> None:
    assert is_cancel_request(text)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "thanks",
        "there is no milk left",
        "stop buying soap",
        "cancel my dentist appointment",
        "never mind the soap, add milk",
        "रद्द करा",  # the Marathi words for undo keep that meaning
    ],
)
def test_har3_words_with_another_meaning_do_not_cancel(text: str) -> None:
    assert not is_cancel_request(text)


@pytest.mark.parametrize(
    ("language", "words", "said"),
    [
        ("en", "never mind", "Cancelled."),
        ("hi", "रहने दो", "रद्द कर दिया."),
        ("mr-IN", "राहू दे", "रद्द केले."),
        ("fr", "cancel", "Cancelled."),
    ],
)
def test_har3_never_mind_closes_the_waiting_question(
    tmp_path: Path, language: str, words: str, said: str
) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(ADD, "soap"), (FIND, "soap")], "It costs Rs 120."]
    assert trial.say("add soap and tell me its price").waiting
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    answer = trial.say(words, request_id="r2", language=language)
    assert (answer.request_id, answer.status, answer.waiting) == ("r2", "done", False)
    assert (answer.shown, answer.language) == (said, language)
    # What was already done stays visible, so nobody thinks it was taken back.
    assert answer.lines == ["✓ soap", "✗ soap"]
    assert trial.runtime.waiting_approvals(trial.phone) == []
    late = trial.runtime.handle_approval(trial.phone, asked.model_copy(update={"decision": "yes"}))
    assert late.status == "failed"
    assert trial.tools.calls == []
    assert len(trial.engine.goals) == 1
    # With nothing left to cancel, the same words go to the engine like any others.
    trial.engine.script = ["All right."]
    assert trial.say(words, request_id="r3", language=language).shown == "All right."


async def _hello(ws: ClientWebSocketResponse, parts: list[str]) -> None:
    await ws.send_str(Hello(format="homie.hello/1", working_parts=parts).model_dump_json())


async def _next(ws: ClientWebSocketResponse, wait_s: float = 5.0) -> str:
    """The next message that is not about settings, which every hello brings."""
    raw = await asyncio.wait_for(ws.receive_str(), timeout=wait_s)
    while '"homie.preferences/1"' in raw:
        raw = await asyncio.wait_for(ws.receive_str(), timeout=wait_s)
    return raw


async def _nothing_more(ws: ClientWebSocketResponse) -> bool:
    try:
        await _next(ws, 0.3)
    except TimeoutError:
        return True
    return False


def _header(trial: Trial, *, approver: bool, label: str = "room") -> dict[str, str]:
    door = trial.runtime.front_door
    code = door.issue_code(HOME, approver=approver)
    pair = Pair(format="homie.pair/1", code=code, label=label, parts=["mic", "screen"])
    return {"Authorization": f"Bearer {door.pair(pair).token}"}


def test_adp2_an_open_phone_is_told_that_its_question_closed(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "soap")], "Rs 120"]

    async def run() -> None:
        async with (
            TestClient(TestServer(trial.runtime.web_app())) as client,
            client.ws_connect("/ws", headers=_header(trial, approver=False)) as room,
            client.ws_connect("/ws", headers=_header(trial, approver=True)) as phone,
        ):
            await _hello(phone, ["screen"])
            await room.send_str(trial.request("price of soap").model_dump_json())
            assert Answer.model_validate_json(await _next(room)).waiting
            card = Approval.model_validate_json(await _next(phone))
            await room.send_str(trial.request("never mind", "r2").model_dump_json())
            assert Answer.model_validate_json(await _next(room)).shown == "Cancelled."
            closed = Answer.model_validate_json(await _next(phone))
            assert (closed.request_id, closed.status) == (card.approval_id, "refused")
            assert closed.shown == "This question is closed."
            # It is told once.
            await room.send_str(trial.request("milk is over", "r3").model_dump_json())
            await _next(room)
            assert await _nothing_more(phone)

    asyncio.run(run())


def test_adp2_a_question_answered_on_one_phone_closes_on_the_other(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "soap")], "Rs 120"]

    async def run() -> None:
        async with (
            TestClient(TestServer(trial.runtime.web_app())) as client,
            client.ws_connect("/ws", headers=_header(trial, approver=False)) as room,
            client.ws_connect("/ws", headers=_header(trial, approver=True)) as one,
            client.ws_connect("/ws", headers=_header(trial, approver=True)) as two,
        ):
            await _hello(one, ["screen"])
            await _hello(two, ["screen"])
            await room.send_str(trial.request("price of soap").model_dump_json())
            card = Approval.model_validate_json(await _next(one))
            assert Approval.model_validate_json(await _next(two)).approval_id == card.approval_id
            yes = card.model_copy(update={"decision": "yes"})
            await one.send_str(yes.model_dump_json())
            assert Answer.model_validate_json(await _next(one)).shown == "Rs 120"
            await _hello(one, ["screen"])  # as the phone page does after each answer
            closed = Answer.model_validate_json(await _next(two))
            assert (closed.request_id, closed.shown) == (
                card.approval_id,
                "This question is closed.",
            )
            # The phone that answered already has its answer and hears nothing more.
            await room.send_str(trial.request("milk is over", "r3").model_dump_json())
            assert await _nothing_more(one)

    asyncio.run(run())


def test_adp2_a_phone_that_is_closing_does_not_cut_off_the_room(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "soap")], "Rs 120"]
    send = web.WebSocketResponse.send_str

    async def broken_for_questions(
        ws: web.WebSocketResponse, data: str, compress: int | None = None
    ) -> None:
        if '"homie.approval/1"' in data:
            raise ConnectionResetError("closing")
        await send(ws, data, compress)

    monkeypatch.setattr(web.WebSocketResponse, "send_str", broken_for_questions)

    async def run() -> None:
        async with (
            TestClient(TestServer(trial.runtime.web_app())) as client,
            client.ws_connect("/ws", headers=_header(trial, approver=False)) as room,
            client.ws_connect("/ws", headers=_header(trial, approver=True)) as phone,
        ):
            await _hello(phone, ["screen"])
            await phone.receive_str()
            await room.send_str(trial.request("price of soap").model_dump_json())
            assert Answer.model_validate_json(await _next(room)).waiting
            await room.send_str(trial.request("milk is over", "r2").model_dump_json())
            assert Answer.model_validate_json(await _next(room)).status == "done"

    asyncio.run(run())
    assert trial.listed() == ["milk"]


def test_adp2_a_phone_hears_each_thing_once_while_others_speak(tmp_path: Path) -> None:
    """A hello answered while a room speaks brings every waiting thing one time."""
    trial = Trial(tmp_path)
    slow = trial.runtime.environments.wire_settings

    hello_next: list[bool] = []

    def slowly(caller: VerifiedCaller) -> list[Preferences]:
        if hello_next:  # the hello is answered slowly, what comes after it is not
            hello_next.clear()
            time.sleep(0.4)
        return slow(caller)

    trial.runtime.environments.wire_settings = slowly
    trial.engine.script = [[(FIND, "soap")], "Rs 120"]

    async def run() -> list[str]:
        async with (
            TestClient(TestServer(trial.runtime.web_app())) as client,
            client.ws_connect("/ws", headers=_header(trial, approver=False)) as room,
            client.ws_connect("/ws", headers=_header(trial, approver=True)) as phone,
        ):
            await room.send_str(trial.request("price of soap").model_dump_json())
            assert Answer.model_validate_json(await _next(room)).waiting
            await room.send_str(trial.request("milk is over", "r2").model_dump_json())
            await _next(room)
            await asyncio.sleep(0.2)
            hello_next.append(True)
            await _hello(phone, ["screen"])
            await asyncio.sleep(0.1)
            await room.send_str(trial.request("tea is over", "r3").model_dump_json())
            heard: list[str] = []
            with suppress(TimeoutError):
                while True:
                    heard.append(await asyncio.wait_for(phone.receive_str(), timeout=0.6))
            return heard

    heard = asyncio.run(run())
    assert len(heard) == len(set(heard))
    assert sum('"homie.approval/1"' in raw for raw in heard) == 1


def _cancel_a_known_phrase_question(trial: Trial) -> None:
    trial.say("milk is over", request_id="r1")
    trial.say("clear the list", request_id="r2")
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    for _ in range(2):  # a repeat of the same request says the same again
        answer = trial.say("never mind", request_id="r3")
        assert (answer.status, answer.shown) == ("done", "Cancelled.")
    assert trial.runtime.waiting_approvals(trial.phone) == []
    late = trial.runtime.handle_approval(trial.phone, asked.model_copy(update={"decision": "yes"}))
    assert late.status == "failed"
    assert trial.listed() == ["milk"]
    assert trial.engine.goals == []


def test_har3_a_question_from_a_known_phrase_is_cancelled_with_the_engine_off(
    tmp_path: Path,
) -> None:
    _cancel_a_known_phrase_question(Trial(tmp_path, kind="off"))


def test_har3_a_question_from_a_known_phrase_is_cancelled_with_the_engine_on(
    tmp_path: Path,
) -> None:
    _cancel_a_known_phrase_question(Trial(tmp_path))


def test_har3_with_the_engine_off_and_nothing_waiting_cancel_words_are_not_understood(
    tmp_path: Path,
) -> None:
    trial = Trial(tmp_path, kind="off")
    assert trial.say("never mind").status == "unsupported"


def test_adp2_the_other_phone_is_told_even_if_the_answering_phone_goes_away(
    tmp_path: Path,
) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "soap")], "Rs 120"]

    async def run() -> None:
        async with (
            TestClient(TestServer(trial.runtime.web_app())) as client,
            client.ws_connect("/ws", headers=_header(trial, approver=False)) as room,
            client.ws_connect("/ws", headers=_header(trial, approver=True)) as one,
            client.ws_connect("/ws", headers=_header(trial, approver=True)) as two,
        ):
            await _hello(one, ["screen"])
            await _hello(two, ["screen"])
            await room.send_str(trial.request("price of soap").model_dump_json())
            card = Approval.model_validate_json(await _next(one))
            await _next(two)
            await one.send_str(card.model_copy(update={"decision": "yes"}).model_dump_json())
            assert Answer.model_validate_json(await _next(one)).shown == "Rs 120"
            await one.close()
            closed = Answer.model_validate_json(await _next(two))
            assert (closed.request_id, closed.shown) == (
                card.approval_id,
                "This question is closed.",
            )
            # It is told once, whatever that phone says next.
            await _hello(two, ["screen"])
            await room.send_str(trial.request("milk is over", "r3").model_dump_json())
            await _next(room)
            assert await _nothing_more(two)

    asyncio.run(run())

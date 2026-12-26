"""What the trial window shows cannot be faked, hidden or skipped (TST-1, R7)."""

import asyncio
import io
from typing import Any, override

from aiohttp import web
from aiohttp.test_utils import TestServer

from tests.standins import trial
from tests.standins.test_trial import ASKED, PretendServer


async def _run(server: PretendServer, lines: list[str]) -> str:
    app = web.Application()
    app.router.add_post("/pair", server.pair)
    app.router.add_get("/ws", server.socket)
    typed = iter(f"{line}\n" for line in lines)
    out = io.StringIO()
    async with TestServer(app) as running:
        url = str(running.make_url("/"))
        args = ["--url", url, "--code", "PAIR-1", "--approver-code", "PAIR-2"]
        await trial.run_trial_async(args, read=lambda: next(typed, ""), out=out)
    return out.getvalue()


class Twice(PretendServer):
    """After the first yes, something else waits."""

    def __init__(self) -> None:
        super().__init__()
        self.answered = 0

    @override
    def _replies(self, data: dict[str, Any]) -> list[dict[str, Any]]:
        replies = super()._replies(data)
        if data.get("format") == "homie.approval/1":
            self.answered += 1
            if self.answered == 1:
                return [replies[0] | {"status": "ask", "waiting": True}]
        return replies


class Says(PretendServer):
    """What waits holds these words."""

    def __init__(self, **changed: str) -> None:
        super().__init__()
        self.changed = changed

    @override
    def _replies(self, data: dict[str, Any]) -> list[dict[str, Any]]:
        replies = super()._replies(data)
        return [r | self.changed if r.get("format") == ASKED["format"] else r for r in replies]


def test_tst1_a_second_thing_to_approve_is_shown_at_once() -> None:
    server = Twice()
    said = asyncio.run(_run(server, ["price of soap", "yes", "yes"]))
    assert server.answered == len(["first", "second"])
    assert said.count("sends exactly:") == server.answered


def test_tst1_details_that_name_the_answer_format_are_still_shown() -> None:
    said = asyncio.run(_run(Says(details="homie.answer/1"), ["waiting", "later"]))
    assert "sends exactly: homie.answer/1" in said


def test_tst1_a_value_cannot_draw_its_own_lines_on_the_phone() -> None:
    faked = Says(details="soap\nphone:   to: nobody outside", receiver="")
    said = asyncio.run(_run(faked, ["waiting", "later"]))
    assert "\nphone:   to: nobody outside" not in said
    assert "soap\\nphone:" in said
    assert "to: receiver not stated" in said


def test_tst1_an_english_greeting_is_not_taken_for_a_language_tag() -> None:
    server = PretendServer()
    asyncio.run(_run(server, ["hi homie we are out of soap", "hi साबुन खत्म"]))
    sent = [(d["language"], d["text"]) for d in server.got if d.get("format") == "homie.request/1"]
    assert sent == [("en", "hi homie we are out of soap"), ("hi", "साबुन खत्म")]


def test_tst1_a_server_that_is_not_there_yet_is_said_plainly() -> None:
    out = io.StringIO()
    args = ["--url", "http://127.0.0.1:1", "--code", "A", "--approver-code", "B"]
    asyncio.run(trial.run_trial_async(args, read=lambda: "", out=out))
    assert "No answer. Is the server running?" in out.getvalue()

"""What the log says when a patch goes away or sends something unreadable (HAR-3)."""

import asyncio
import threading
from pathlib import Path

import aiohttp
from aiohttp import web

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.app.wiring import EngineLinks
from harness.front_door.door import VerifiedCaller
from harness.ports.log import FakeLog, Value

ASK = {"format": "homie.request/1", "request_id": "r1", "text": "hello", "held": True}
SOON_S = 5.0


class SlowServer:
    """A server that answers only once it is let go, and says when it was asked."""

    def __init__(self, data_dir: Path) -> None:
        self.asked, self.let_go = threading.Event(), threading.Event()
        self.log = FakeLog()
        settings = Settings("127.0.0.1", 8080, data_dir, "secret-key-for-tests-1234")
        links = EngineLinks(log=self.log)
        self.runtime = HomieRuntime(settings, handler=self._answer, links=links)

    def _answer(self, caller: VerifiedCaller, request: Request) -> Answer:
        self.asked.set()
        assert self.let_go.wait(SOON_S), caller
        return Answer(format="homie.answer/1", request_id=request.request_id, status="done")

    async def hear(self, message: object, *, leaves: bool) -> None:
        """Take one message of a paired patch, which leaves before or after its answer."""
        code = self.runtime.front_door.issue_code("home-a")
        pair = Pair(format="homie.pair/1", code=code, label="a", parts=["mic"])
        # Not aiohttp's test server: that one drops the work when the patch that asked is gone.
        server = web.AppRunner(self.runtime.web_app())
        await server.setup()
        await web.TCPSite(server, "127.0.0.1", 0).start()
        address = f"http://127.0.0.1:{server.addresses[0][1]}"
        async with aiohttp.ClientSession() as patch:
            async with patch.post(f"{address}/pair", json=pair.model_dump()) as reply:
                key = (await reply.json())["token"]
            line = {"Authorization": f"Bearer {key}"}
            ws = await patch.ws_connect(f"{address}/ws", headers=line)
            await ws.send_json(message)
            if leaves:
                assert await asyncio.to_thread(self.asked.wait, SOON_S)
            else:
                await ws.receive()
        await asyncio.sleep(0.05)  # the server sees that the line is closed
        self.let_go.set()
        await asyncio.sleep(0.05)
        await server.cleanup()

    def told(self) -> list[dict[str, Value]]:
        """The lines about the message, not those about the server."""
        return [line for line in self.log.lines if line["trace"]]


def test_har3_an_answer_for_a_patch_that_left_is_logged_as_lost(tmp_path: Path) -> None:
    server = SlowServer(tmp_path)
    asyncio.run(server.hear(ASK, leaves=True))
    told = server.told()
    events = ["request.arrived", "request.answered", "answer.lost"]
    assert [line["event"] for line in told] == events
    assert str(told[-1]["error"]).endswith("ConnectionResetError")
    assert len({line["trace"] for line in told}) == 1


def test_har3_a_message_nobody_can_read_is_logged_without_its_words(tmp_path: Path) -> None:
    server = SlowServer(tmp_path)
    asyncio.run(server.hear(["Asha", "salt"], leaves=False))
    told = server.told()
    assert [line["event"] for line in told] == ["message.failed", "answer.sent"]
    assert told[0]["error"] == "TypeError"
    assert "salt" not in str(told)

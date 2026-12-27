"""A running home for the scenarios: the real web server and the real encrypted files.

Two things outside Homie are written here, because no test may need the internet: what the
model answers, and the shop. A test can also ask for a pretend disk, which can fail on purpose.
"""

import asyncio
import json
from collections.abc import AsyncGenerator, Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, override

import pytest
from aiohttp import ClientSession
from aiohttp.test_utils import TestServer
from google.adk.models import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from mcp.server.mcpserver import MCPServer
from pydantic import Field

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from harness.adapters.adk.engine import AdkEngine
from harness.adapters.clock.system_clock import SystemClock
from harness.adapters.mcp_client.client import McpTools
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.app.engine_settings import EngineSettings
from harness.app.runtime import EngineLinks, HomieRuntime
from harness.app.settings import Settings
from harness.ports.clock import ClockPort
from harness.ports.storage import FakeStore
from harness.runner.job_types import JobConfig

SKILLS = Path(__file__).parents[3] / "items" / "skills"
HOME, NEXT_DOOR = "home-alpha", "home-beta"
MAIN_KEY = "a-key-for-tests-only"
PATCHES = {
    "bathroom": ["mic", "speaker", "light"],
    "kitchen": ["mic", "speaker", "screen", "light", "button"],
    "fridge": ["mic", "screen", "light", "button"],
    "phone": ["screen"],
}


class WrittenModel(BaseLlm):
    """Makes the calls that a test wrote down, one for each turn, and then says its last words."""

    model: str = "written"
    calls: list[tuple[str, str]] = Field(default_factory=list[tuple[str, str]])
    last: str = "Here you are."

    @override
    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse]:
        """The next call that has no answer yet, or the last words."""
        del stream
        said = [p for c in llm_request.contents for p in c.parts or []]
        done = sum(1 for p in said if p.function_response) + (said[0].text or "").count("\n- ")
        part = types.Part(text=self.last)
        if done < len(self.calls):
            name, value = self.calls[done]
            call = types.FunctionCall(name=name.replace(".", "_"), args={"value": value})
            part = types.Part(function_call=call)
        used = types.GenerateContentResponseUsageMetadata(
            prompt_token_count=700, candidates_token_count=30
        )
        yield LlmResponse(content=types.Content(role="model", parts=[part]), usage_metadata=used)


class Shop:
    """A shop that speaks MCP in memory. What it replies can be set by a test."""

    def __init__(self) -> None:
        self.reply = "soap: Rs 35"
        self.breaks = False
        self.asked: list[str] = []

    def server(self) -> MCPServer:
        """The shop's own server."""
        server = MCPServer("shop", log_level="CRITICAL")

        @server.tool()
        def price(value: str) -> str:
            """Say what one thing costs."""
            self.asked.append(value)
            if self.breaks:
                raise RuntimeError("the shop's till fell over")
            return self.reply

        return server


class MovingClock(SystemClock):
    """The real clock, which a test can put forward."""

    ahead = 0.0

    @override
    def now(self, *, deadline_s: float) -> float:
        return super().now(deadline_s=deadline_s) + self.ahead


@dataclass
class House:
    """A home with the lists skill and its patches, as a person in it sees it."""

    folder: Path
    loop: asyncio.Runner
    disk: FakeStore | None = None
    model: WrittenModel | None = None
    limits: JobConfig = field(default_factory=JobConfig)
    clock: MovingClock = field(default_factory=MovingClock)
    shop: Shop = field(default_factory=Shop)
    keys: dict[tuple[str, str], str] = field(default_factory=dict[tuple[str, str], str])
    heard: list[Answer] = field(default_factory=list[Answer])

    def start(self) -> None:
        """Start Homie on this home's files."""
        clock: ClockPort = self.clock
        settings = Settings(
            "127.0.0.1", 0, self.folder, MAIN_KEY,
            named_homes=(HOME, NEXT_DOOR),
            engine=EngineSettings(kind="adk" if self.model else "off", config=self.limits),
        )  # fmt: skip
        links = None
        if model := self.model:
            tools = McpTools({"shop": self.shop.server()})
            links = EngineLinks(AdkEngine(lambda: model), tools, {("shop", "price"): "looks"})
        self.homie = HomieRuntime(settings, store=self.disk, clock=clock, links=links)
        if model:
            self.homie.make_trial()
        self.server = TestServer(self.homie.web_app())
        self.loop.run(self.server.start_server())

    def stop(self) -> None:
        """Stop the server. What it kept stays in the files."""
        self.loop.run(self.server.close())

    def switch_on(self, name: str, home: str = HOME) -> None:
        """Install one skill of the repository, and switch it on."""
        text = (SKILLS / name / "item.json").read_text("utf-8")
        item = Item.model_validate(json.loads(text))
        self.homie.registry.install(home, item)
        self.homie.registry.switch_on(home, item.id)

    def pair(self, patch: str, home: str = HOME) -> None:
        """Pair a patch, with a code as the owner would get it."""
        code = self.homie.front_door.issue_code(home, approver=patch == "phone")
        message = Pair(format="homie.pair/1", code=code, label=patch, parts=PATCHES[patch])
        self.keys[home, patch] = self.homie.front_door.pair(message).token

    def say(
        self,
        text: str,
        at: str = "bathroom",
        *,
        number: str = "",
        key: str = "",
        language: str = "en",
    ) -> Answer:
        """Send what was said over a real connection, as a patch does, and wait for the answer."""
        words = self.words(text, number or f"b-{len(self.heard) + 1}", language)
        return self.loop.run(self.send(words, key or self.keys[HOME, at]))

    @staticmethod
    def words(text: str, number: str, language: str = "en") -> dict[str, object]:
        """What a patch sends for something that was said."""
        return {"format": "homie.request/1", "request_id": number, "text": text,
                "held": True, "language": language}  # fmt: skip

    async def send(self, words: dict[str, object], key: str) -> Answer:
        """One message to the real web server, and what comes back."""
        async with ClientSession() as patch, self._line(patch, key) as line:
            await line.send_str(json.dumps(words))
            answer = Answer.model_validate_json(await line.receive_str())
        self.heard.append(answer)
        return answer

    def decide(self, decision: str) -> tuple[Approval, Answer]:
        """Open the phone, see what waits there, and answer it."""
        return self.loop.run(self._decide(decision))

    async def _decide(self, decision: str) -> tuple[Approval, Answer]:
        hello = {"format": "homie.hello/1", "working_parts": ["screen"], "language": "en"}
        async with ClientSession() as phone, self._line(phone, self.keys[HOME, "phone"]) as line:
            await line.send_str(json.dumps(hello))
            asked = Approval.model_validate_json(await line.receive_str())
            told = asked.model_copy(update={"decision": decision})
            await line.send_str(told.model_dump_json())
            return asked, Answer.model_validate_json(await line.receive_str())

    def _line(self, patch: ClientSession, key: str) -> Any:
        header = {"Authorization": f"Bearer {key}"}
        return patch.ws_connect(self.server.make_url("/ws"), headers=header)

    def shopping_list(self, home: str = HOME) -> list[str]:
        """What stands on the list. A real disk is opened anew, as after a restart."""
        disk = self.disk or SqlCipherStore(self.folder, MAIN_KEY)
        return [entry.value for entry in disk.list_entries(home, "shopping", deadline_s=2.0)]


@contextmanager
def running(
    folder: Path,
    patches: Sequence[str] = ("bathroom",),
    **more: Any,
) -> Generator[House]:
    """A running home with the lists skill on and these patches paired."""
    with asyncio.Runner() as loop:
        house = House(folder, loop, **more)
        house.start()
        house.switch_on("lists")
        for patch in patches:
            house.pair(patch)
        yield house
        house.stop()


@pytest.fixture(params=["real", "pretend"])
def house(tmp_path: Path, request: pytest.FixtureRequest) -> Generator[House]:
    """A home with a paired bathroom patch, with a real or a pretend disk."""
    with running(tmp_path, disk=None if request.param == "real" else FakeStore()) as house:
        yield house


@pytest.fixture
def family(tmp_path: Path) -> Generator[House]:
    """A home with a patch in the bathroom, in the kitchen and at the fridge."""
    with running(tmp_path, ("bathroom", "kitchen", "fridge")) as house:
        yield house


@pytest.fixture
def pretend_disk(tmp_path: Path) -> Generator[tuple[House, FakeStore]]:
    """The same home with a pretend disk, which can be told to fail."""
    disk = FakeStore()
    with running(tmp_path, disk=disk) as house:
        yield house, disk


@pytest.fixture
def shopper(tmp_path: Path) -> Generator[House]:
    """A trial home with a model, the pretend shop's skill, and a phone that says yes or no."""
    with running(tmp_path, ("bathroom", "phone"), model=WrittenModel()) as house:
        house.switch_on("demo-shop")
        yield house

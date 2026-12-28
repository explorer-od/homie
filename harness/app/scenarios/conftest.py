"""A running home for the scenarios: the real web server, the real encrypted files, the real log.

Nothing here takes the place of a part of Homie. What can't be played this way has no scenario.
"""

import asyncio
import json
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from aiohttp import ClientSession
from aiohttp.test_utils import TestServer

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings

SKILLS = Path(__file__).parents[3] / "items" / "skills"
HOME, NEXT_DOOR = "home-alpha", "home-beta"
MAIN_KEY = "a-key-for-tests-only"
PATCHES = {
    "bathroom": ["mic", "speaker", "light"],
    "kitchen": ["mic", "speaker", "screen", "light", "button"],
    "fridge": ["mic", "screen", "light", "button"],
}


@dataclass
class House:
    """A home with the lists skill and its patches, as a person in it sees it."""

    folder: Path
    loop: asyncio.Runner
    keys: dict[tuple[str, str], str] = field(default_factory=dict[tuple[str, str], str])
    heard: list[Answer] = field(default_factory=list[Answer])

    def start(self) -> None:
        """Start Homie on this home's files."""
        settings = Settings("127.0.0.1", 0, self.folder, MAIN_KEY, named_homes=(HOME, NEXT_DOOR))
        self.homie = HomieRuntime(settings)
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
        code = self.homie.front_door.issue_code(home)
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

    def _line(self, patch: ClientSession, key: str) -> Any:
        header = {"Authorization": f"Bearer {key}"}
        return patch.ws_connect(self.server.make_url("/ws"), headers=header)

    def kept(self, collection: str, home: str = HOME) -> list[str]:
        """What a collection holds. The files are opened anew, as after a restart."""
        disk = SqlCipherStore(self.folder, MAIN_KEY)
        return [entry.value for entry in disk.list_entries(home, collection, deadline_s=2.0)]


@contextmanager
def running(
    folder: Path,
    patches: Sequence[str] = ("bathroom",),
) -> Generator[House]:
    """A running home with the lists skill on and these patches paired."""
    with asyncio.Runner() as loop:
        house = House(folder, loop)
        house.start()
        house.switch_on("lists")
        for patch in patches:
            house.pair(patch)
        yield house
        house.stop()


@pytest.fixture
def house(tmp_path: Path) -> Generator[House]:
    """A home with a paired bathroom patch."""
    with running(tmp_path) as house:
        yield house


@pytest.fixture
def family(tmp_path: Path) -> Generator[House]:
    """A home with a patch in the bathroom, in the kitchen and at the fridge."""
    with running(tmp_path, ("bathroom", "kitchen", "fridge")) as house:
        yield house

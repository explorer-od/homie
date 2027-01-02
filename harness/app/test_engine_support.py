"""A trial home with the lists item and a pretend shop, a patch and an approving phone."""

from pathlib import Path

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.engine_settings import EngineSettings
from harness.app.runtime import EngineLinks, HomieRuntime
from harness.app.settings import Settings
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.engine import FakeEngine
from harness.ports.storage import FakeStore
from harness.ports.tools import FakeTools
from harness.runner.job_types import JobConfig

FIND = "demo.shop.find"
LISTS = Path(__file__).parents[2] / "items" / "skills" / "lists" / "item.json"
SHOP = Item.model_validate(
    {
        "format": "homie.item/1",
        "id": "demo.shop",
        "kind": "skill",
        "version": "1",
        "title": "Demo shop",
        "abilities": [
            {
                "id": FIND,
                "action": "tool.call",
                "connection": "demo",
                "tool": "find",
                "about": "home",
                "effect": "looks",
                "leaves": "yes",
                "receiver": "demo shop",
            }
        ],
    }
)
HOME = "home-trial"


def settings_for(data_dir: Path, kind: str, config: JobConfig | None = None) -> Settings:
    """Settings with the engine on or off."""
    engine = EngineSettings(kind=kind, config=config or JobConfig())
    return Settings("127.0.0.1", 8080, data_dir, "a-key-for-tests-only", engine=engine)


class Trial:
    """One running server with its stand-ins."""

    def __init__(
        self,
        data_dir: Path,
        *,
        kind: str = "adk",
        mark: bool = True,
        config: JobConfig | None = None,
        store: FakeStore | None = None,
    ) -> None:
        self.engine = FakeEngine()
        self.tools = FakeTools()
        self.tools.replies[("demo", "find")] = "Rs 120"
        self.store = store or FakeStore()
        self.runtime = HomieRuntime(
            settings_for(data_dir, kind, config),
            store=self.store,
            clock=FakeClock(1000.0),
            links=EngineLinks(self.engine, self.tools, {("demo", "find"): "looks"}),
        )
        if mark:
            self.runtime.make_trial()
        lists = Item.model_validate_json(LISTS.read_text(encoding="utf-8"))
        for item in (lists, SHOP):
            self.runtime.registry.install(HOME, item)
            self.runtime.registry.switch_on(HOME, item.id)
        self.patch = self._pair(approver=False, label="x-later" if store is not None else "x")
        self.phone = self._pair(approver=True)

    def _pair(self, *, approver: bool, label: str = "x") -> VerifiedCaller:
        door = self.runtime.front_door
        code = door.issue_code(HOME, approver=approver)
        message = Pair(format="homie.pair/1", code=code, label=label, parts=["mic", "screen"])
        return door.verify(door.pair(message).token)

    def request(self, text: str, request_id: str = "r1", language: str = "en") -> Request:
        """One request as a patch sends it."""
        return Request(
            format="homie.request/1",
            request_id=request_id,
            text=text,
            held=True,
            language=language,
        )

    def say(self, text: str, request_id: str = "r1", language: str = "en") -> Answer:
        """Say something at the patch."""
        return self.runtime.handle_request(self.patch, self.request(text, request_id, language))

    def listed(self) -> list[str]:
        """What is on the shopping list."""
        return [e.value for e in self.runtime.records.read(HOME, "shopping")]

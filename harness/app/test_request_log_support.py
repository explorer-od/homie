"""Two homes with a log to look into, for the tests of the request log (REC-5)."""

from dataclasses import dataclass
from pathlib import Path

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.app.wiring import EngineLinks
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.log import FakeLog, Value
from harness.ports.storage import FakeStore

NOTES, DIARY = "demo.notes", "demo.diary"
MARKER = "zanzibar"  # a private word that no log line may hold
PATCH_ADDRESS = "10.0.0.5"
Line = dict[str, Value]


def make_item(item_id: str, verb: str, **about: str) -> Item:
    """An item that keeps notes, understood by a verb of its own."""
    abilities = [
        ("add", "collection.add", f"^{verb} (?P<entry>.+)$"),
        ("list", "collection.list", f"^read {verb}$"),
        ("undo", "collection.undo", f"^undo {verb}$"),
    ]
    return Item.model_validate(
        {
            "format": "homie.item/1",
            "id": item_id,
            "kind": "skill",
            "version": "1.0.0",
            "title": f"Notes of {MARKER}",
            "collections": ["notes"],
            "abilities": [
                {
                    "id": f"{item_id}.{name}",
                    "action": action,
                    "collection": "notes",
                    "dedupe": True,
                    "phrases": [
                        {
                            "language": "en",
                            "pattern": pattern,
                            "reply_done": "Kept {entry}.",
                            "reply_exists": "{entry} is there.",
                            "reply_failed": "Could not keep that.",
                        }
                    ],
                    **about,
                }
                for name, action, pattern in abilities
            ],
        }
    )


@dataclass
class House:
    """One server for two homes that are set up differently, with a log to look into."""

    runtime: HomieRuntime
    store: FakeStore
    clock: FakeClock
    log: FakeLog
    kitchen: VerifiedCaller
    study: VerifiedCaller

    def say(self, caller: VerifiedCaller, text: str, number: str = f"{MARKER}-1") -> Answer:
        """Ask for something, as this patch."""
        request = Request(format="homie.request/1", request_id=number, text=text, held=True)
        return self.runtime.handle_request(caller, request)

    def told(self, *names: str) -> list[tuple[Value, ...]]:
        """The event of each line, with the named fields it has."""
        return [
            (line["event"], *(line[name] for name in names if name in line))
            for line in self.log.lines
        ]


def paired(runtime: HomieRuntime, home: str, *, approver: bool = False) -> VerifiedCaller:
    code = runtime.front_door.issue_code(home, approver=approver)
    message = Pair(
        format="homie.pair/1", code=code, label=f"{MARKER} room", parts=["mic", "speaker"]
    )
    _patch, key = runtime.web_door.pair(message, PATCH_ADDRESS)
    return runtime.front_door.verify(key)


def make_house(data_dir: Path) -> House:
    """Two homes with an item each, and one patch in each home."""
    store, clock, log = FakeStore(), FakeClock(), FakeLog()
    settings = Settings("127.0.0.1", 8080, data_dir, "secret-key-for-tests-1234")
    runtime = HomieRuntime(settings, store=store, clock=clock, links=EngineLinks(log=log))
    for home, item in (
        (f"{MARKER}-a", make_item(NOTES, "note")),
        ("home-b", make_item(DIARY, "write")),
    ):
        runtime.registry.install(home, item)
        runtime.registry.switch_on(home, item.id)
    kitchen, study = paired(runtime, f"{MARKER}-a"), paired(runtime, "home-b")
    return House(runtime, store, clock, log, kitchen, study)

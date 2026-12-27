"""Tests that a new way in, or a new part, can't leave its lines out of the log (HAR-3, DOR-5)."""

import ast
import inspect
from collections.abc import Callable
from pathlib import Path

import pytest

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from harness.adapters.web.http_server import HttpAuthError
from harness.app.answers import plain
from harness.app.runtime import HomieRuntime
from harness.app.test_request_log_support import MARKER, PATCH_ADDRESS, House, make_house
from harness.app.web_door import WebDoor

HARNESS = Path(__file__).resolve().parents[1]
APPROVAL = Approval(
    format="homie.approval/1",
    approval_id="ask-1",
    job_id="job-1",
    title=MARKER,
    details=MARKER,
    undoable=False,
    expires_at=1,
    decision="yes",
)
ANSWER = plain("r1", "en", "done", MARKER)

# Every way to get an answer out of the server. A new one belongs here, with its lines.
ASK: dict[str, Callable[[House], object]] = {
    "handle_request": lambda house: house.say(house.kitchen, f"note {MARKER}"),
    "handle_approval": lambda house: house.runtime.handle_approval(house.kitchen, APPROVAL),
}
# Everything the web server tells or asks the front door, while the store can't be read.
AT_THE_DOOR: dict[str, Callable[[House], object]] = {
    "pair": lambda house: house.runtime.web_door.pair(
        Pair(format="homie.pair/1", code="PAIR-1", label=MARKER, parts=["mic"]), PATCH_ADDRESS
    ),
    "verify": lambda house: house.runtime.web_door.verify(MARKER, PATCH_ADDRESS),
    "hello": lambda house: house.runtime.web_door.hello(
        house.kitchen, Hello(format="homie.hello/1", working_parts=["mic"])
    ),
    "sent": lambda house: house.runtime.web_door.sent(house.kitchen, ANSWER),
    "lost": lambda house: house.runtime.web_door.lost(house.kitchen, "r1", "TimeoutError"),
    "failed": lambda house: house.runtime.web_door.failed(house.kitchen, "r1", "ValueError"),
}


@pytest.fixture
def house(tmp_path: Path) -> House:
    return make_house(tmp_path)


def test_har3_every_way_to_get_an_answer_is_followed_from_arrival(house: House) -> None:
    public = inspect.getmembers(HomieRuntime, inspect.isfunction)
    ways = {
        name
        for name, method in public
        if not name.startswith("_")
        and inspect.signature(method).return_annotation in (Answer, "Answer")
    }
    assert ways == set(ASK)
    for ask in ASK.values():
        house.log.lines.clear()
        ask(house)
        events = [line["event"] for line in house.log.lines]
        assert (events[0], events[-1]) == ("request.arrived", "request.answered")


def test_dor5_everything_that_happens_at_the_door_is_told(house: House) -> None:
    public = inspect.getmembers(WebDoor, inspect.isfunction)
    assert {name for name, _method in public if not name.startswith("_")} == set(AT_THE_DOOR)
    house.runtime.front_door.remove(house.kitchen.home_id, house.kitchen.patch_id)
    for happen in AT_THE_DOOR.values():
        house.log.lines.clear()
        try:
            happen(house)
        except HttpAuthError:
            assert [line["event"] for line in house.log.lines] == ["door.refused"]
        assert len(house.log.lines) == 1


def test_rec5_only_the_owners_commands_write_to_the_output() -> None:
    """A part that printed a line of its own would get round the list of what a line may hold."""
    writers: set[str] = set()
    for path in HARNESS.rglob("*.py"):
        if path.name.startswith("test_"):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        names |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
        if names & {"print", "stdout", "stderr"}:
            writers.add(path.relative_to(HARNESS).as_posix())
    # The commands of the owner, and the log's own way out when the disk is full.
    assert writers == {"app/owner.py", "app/runtime.py", "adapters/file_log/file_log.py"}

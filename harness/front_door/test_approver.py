"""An approver is paired with its own kind of code, and a patch never becomes one (DOR-1)."""

from contracts.generated.homie_pair_1 import Pair
from harness.front_door.door import FrontDoor, VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService


def _pair(door: FrontDoor, code: str) -> VerifiedCaller:
    message = Pair(format="homie.pair/1", code=code, label="x", parts=["screen"])
    return door.verify(door.pair(message).token)


def test_dor1_only_an_approver_code_makes_an_approver() -> None:
    clock = FakeClock(100.0)
    door = FrontDoor(RecordsService(FakeStore(), clock), clock)
    phone = _pair(door, door.issue_code("home-a", approver=True))
    patch = _pair(door, door.issue_code("home-b"))
    assert (phone.approver, phone.home_id) == (True, "home-a")
    assert (patch.approver, patch.home_id) == (False, "home-b")
    assert door.update_parts(phone, ["mic"]).approver
    assert not door.update_parts(patch, ["mic"]).approver

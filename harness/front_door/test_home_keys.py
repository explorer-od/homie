"""The list of a home's keys: one from the last release, and one that others keep changing."""

import json

import pytest

from harness.front_door.door import FrontDoor, FrontDoorUnavailableError
from harness.front_door.owners import NOBODY, Ownership
from harness.front_door.test_owners import HOME, Homes
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageError
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService

LIST = ("_system", "home_keys", HOME)


@pytest.fixture
def homes() -> Homes:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    return Homes(FrontDoor(records, FakeClock(100.0)), records)


def test_dor3_a_home_from_the_last_release_keeps_its_people_and_their_patches(homes: Homes) -> None:
    first, patch = homes.pair(member="asha"), homes.pair().patch_id
    keys = json.loads(homes.records.get_kv(*LIST) or "")
    homes.records.put_kv(*LIST, json.dumps(list(keys)))
    assert homes.door.people(HOME) == ("asha",)
    homes.door.set_ownership(HOME, patch, ["asha"], personal=True)
    second = homes.pair(member="asha")
    assert homes.door.remove(HOME, first.patch_id)
    assert homes.door.ownership(HOME, patch) == Ownership(personal=True, people=("asha",))
    assert homes.door.remove(HOME, second.patch_id)
    assert homes.door.ownership(HOME, patch) == Ownership(personal=True, people=())


def test_dor3_a_list_of_keys_that_never_stops_changing_is_said_and_can_be_tried_again(
    homes: Homes, monkeypatch: pytest.MonkeyPatch
) -> None:
    phone, patch = homes.pair(member="asha"), homes.pair().patch_id
    homes.door.set_ownership(HOME, patch, ["asha"], personal=True)

    def beaten(*_: object) -> bool:
        return False

    with monkeypatch.context() as patched:
        patched.setattr(homes.records, "put_kv_if", beaten)
        with pytest.raises(FrontDoorUnavailableError):
            homes.pair(member="ravi")
        with pytest.raises(StorageError):
            homes.door.remove(HOME, phone.patch_id)
    # The phone is refused and its patch is nobody's already; removing it again finishes.
    assert not homes.door.has(HOME, phone.patch_id)
    assert homes.door.people(HOME) == ()
    assert homes.door.ownership(HOME, patch) == Ownership(personal=True, people=())
    assert homes.door.remove(HOME, phone.patch_id)
    assert not homes.door.remove(HOME, phone.patch_id)


def test_dor3_an_owner_saved_after_its_patch_was_removed_counts_for_nothing(homes: Homes) -> None:
    homes.pair(member="asha")
    patch = homes.pair().patch_id
    homes.door.set_ownership(HOME, patch, ["asha"], personal=True)
    late = homes.records.get_kv(HOME, "owners", patch) or ""
    assert homes.door.remove(HOME, patch)
    homes.records.put_kv(HOME, "owners", patch, late)
    assert homes.door.ownership(HOME, patch) == NOBODY

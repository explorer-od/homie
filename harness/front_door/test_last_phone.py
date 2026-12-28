"""A person whose last phone is removed keeps no patch (DOR-3, from 006 R1 and R3)."""

from collections.abc import Sequence

import pytest

from harness.front_door.door import FrontDoor
from harness.front_door.owners import Ownership
from harness.front_door.test_owners import HOME, OTHER, Homes
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageFullError
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService


@pytest.fixture
def homes() -> Homes:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    return Homes(FrontDoor(records, FakeClock(100.0)), records)


def _restarted(homes: Homes) -> FrontDoor:
    return FrontDoor(homes.records, FakeClock(100.0))


def _set_up(homes: Homes, home: str, people: Sequence[str]) -> tuple[str, str]:
    """A patch of Asha's own and one that everybody named shares."""
    hers, shared = homes.pair(home).patch_id, homes.pair(home).patch_id
    homes.door.set_ownership(home, hers, ["asha"], personal=True)
    homes.door.set_ownership(home, shared, people, personal=False)
    return hers, shared


def test_dor3_removing_a_persons_last_phone_takes_their_name_off_every_patch(homes: Homes) -> None:
    phone = homes.pair(member="asha")
    homes.pair(member="ravi")
    homes.pair(OTHER, member="asha")
    hers, shared = _set_up(homes, HOME, ["asha", "ravi"])
    elsewhere, _ = _set_up(homes, OTHER, ["asha"])
    assert homes.door.remove(HOME, phone.patch_id)
    after = _restarted(homes)
    assert after.ownership(HOME, hers) == Ownership(personal=True, people=())
    assert after.ownership(HOME, shared) == Ownership(personal=False, people=("ravi",))
    assert after.ownership(OTHER, elsewhere) == Ownership(personal=True, people=("asha",))


def test_dor3_a_new_phone_under_the_same_name_gets_nothing_until_the_admin_says(
    homes: Homes,
) -> None:
    phone = homes.pair(member="asha")
    hers, shared = _set_up(homes, HOME, ["asha"])
    homes.door.remove(HOME, phone.patch_id)
    homes.pair(member="asha")
    assert homes.door.ownership(HOME, hers) == Ownership(personal=True, people=())
    assert homes.door.ownership(HOME, shared) == Ownership(personal=False, people=())
    homes.door.set_ownership(HOME, hers, ["asha"], personal=True)
    assert homes.door.ownership(HOME, hers) == Ownership(personal=True, people=("asha",))


def test_dor3_somebody_with_another_phone_keeps_their_patches(homes: Homes) -> None:
    lost, kept = homes.pair(member="asha"), homes.pair(member="asha")
    hers, shared = _set_up(homes, HOME, ["asha"])
    homes.door.remove(HOME, lost.patch_id)
    assert homes.door.ownership(HOME, hers).people == ("asha",)
    assert homes.door.ownership(HOME, shared).people == ("asha",)
    homes.door.remove(HOME, kept.patch_id)
    assert homes.door.ownership(HOME, hers).people == ()


def test_dor3_a_name_left_behind_earlier_is_cleared_when_it_is_paired_again(homes: Homes) -> None:
    """An earlier version kept the name after the last phone went."""
    hers = homes.pair().patch_id
    homes.records.put_kv(HOME, "owners", hers, '{"personal": true, "people": ["asha"]}')
    homes.pair(member="asha")
    assert homes.door.ownership(HOME, hers) == Ownership(personal=True, people=())


def test_dor3_a_phone_is_not_removed_if_its_patches_cannot_be_cleared(
    homes: Homes, monkeypatch: pytest.MonkeyPatch
) -> None:
    phone = homes.pair(member="asha")
    hers, _ = _set_up(homes, HOME, ["asha"])

    def full(*_: object) -> None:
        raise StorageFullError("full")

    with monkeypatch.context() as patched:
        patched.setattr(homes.records, "put_kv", full)
        with pytest.raises(StorageFullError):
            homes.door.remove(HOME, phone.patch_id)
    # The phone is still paired and the patch still theirs: the admin tries again.
    assert homes.door.has(HOME, phone.patch_id)
    assert homes.door.people(HOME) == ("asha",)
    assert homes.door.ownership(HOME, hers).people == ("asha",)
    assert homes.door.remove(HOME, phone.patch_id)
    assert homes.door.ownership(HOME, hers).people == ()

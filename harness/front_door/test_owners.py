"""Who a phone belongs to, and who owns a patch (DOR-1, from 006 R1)."""

import json
from dataclasses import dataclass

import pytest

from contracts.generated.homie_pair_1 import Pair
from harness.front_door.door import FrontDoor, FrontDoorUnavailableError, VerifiedCaller
from harness.front_door.owners import NOBODY, OwnerError, Ownership
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageError, StorageFullError
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService

HOME, OTHER = "home-a", "home-b"


@dataclass
class Homes:
    """A front door with its records."""

    door: FrontDoor
    records: RecordsService
    _seq: int = 0

    def pair(self, home: str = HOME, *, approver: bool = False, member: str = "") -> VerifiedCaller:
        """Pair something new with a fresh code, and verify its key."""
        self._seq += 1
        code = self.door.issue_code(home, approver=approver, member=member)
        message = Pair(format="homie.pair/1", code=code, label=f"x-{self._seq}", parts=["screen"])
        return self.door.verify(self.door.pair(message).token)


@pytest.fixture
def homes() -> Homes:
    clock = FakeClock(100.0)
    records = RecordsService(FakeStore(), clock)
    return Homes(FrontDoor(records, clock), records)


def test_dor1_the_code_says_whose_the_new_phone_is(homes: Homes) -> None:
    admin, member = homes.pair(approver=True), homes.pair(member="asha")
    patch = homes.pair()
    assert (admin.role, admin.person, admin.approver) == ("admin", "admin", True)
    assert (member.role, member.person, member.approver) == ("member", "asha", False)
    assert (patch.role, patch.person, patch.approver) == ("patch", "", False)
    assert homes.door.update_parts(member, ["mic"]).person == "asha"
    assert homes.door.people(HOME) == ("admin", "asha")
    assert homes.door.people(OTHER) == ()


def test_dor1_a_phone_paired_before_members_is_the_admins(homes: Homes) -> None:
    """Keys saved by the last release say only whether the phone may approve."""
    code = homes.door.issue_code(HOME, approver=True)
    message = Pair(format="homie.pair/1", code=code, label="x", parts=["screen"])
    paired = homes.door.pair(message)
    raw = homes.records.get_kv(HOME, "patches", paired.patch_id)
    assert raw
    old = {k: v for k, v in json.loads(raw).items() if k not in ("role", "person")}
    homes.records.put_kv(HOME, "patches", paired.patch_id, json.dumps(old))
    caller = homes.door.verify(paired.token)
    assert (caller.role, caller.person, caller.approver) == ("admin", "admin", True)


@pytest.mark.parametrize("name", [" ", "admin", "a" * 65, "as\nha", " asha"])
def test_dor1_a_member_needs_a_name_of_their_own(homes: Homes, name: str) -> None:
    with pytest.raises(OwnerError):
        homes.door.issue_code(HOME, member=name)


def test_dor1_one_code_makes_one_thing(homes: Homes) -> None:
    with pytest.raises(OwnerError):
        homes.door.issue_code(HOME, approver=True, member="asha")


def test_dor1_a_patch_nobody_set_up_is_shared_by_nobody(homes: Homes) -> None:
    patch = homes.pair()
    assert homes.door.ownership(HOME, patch.patch_id) == NOBODY
    assert Ownership(personal=False, people=()) == NOBODY


def test_dor1_a_patch_is_personal_or_shared_by_named_people(homes: Homes) -> None:
    patch = homes.pair()
    homes.pair(member="asha")
    homes.pair(member="ravi")
    homes.door.set_ownership(HOME, patch.patch_id, ["asha"], personal=True)
    assert homes.door.ownership(HOME, patch.patch_id) == Ownership(personal=True, people=("asha",))
    homes.door.set_ownership(HOME, patch.patch_id, ["ravi", "asha", "ravi"], personal=False)
    assert homes.door.ownership(HOME, patch.patch_id) == Ownership(
        personal=False, people=("asha", "ravi")
    )


@pytest.mark.parametrize(
    ("people", "personal"),
    [([], True), (["asha", "ravi"], True), (["nobody-here"], False)],  # who, and whether personal
)
def test_dor1_a_patch_is_given_only_to_people_of_the_home(
    homes: Homes, people: list[str], *, personal: bool
) -> None:
    patch = homes.pair()
    homes.pair(member="asha")
    homes.pair(member="ravi")
    with pytest.raises(OwnerError):
        homes.door.set_ownership(HOME, patch.patch_id, people, personal=personal)
    assert homes.door.ownership(HOME, patch.patch_id) == NOBODY


def test_dor1_only_a_patch_of_that_home_is_owned(homes: Homes) -> None:
    patch, phone = homes.pair(), homes.pair(member="asha")
    theirs = homes.pair(OTHER)
    for patch_id in (phone.patch_id, theirs.patch_id, "patch-none"):
        with pytest.raises(OwnerError):
            homes.door.set_ownership(HOME, patch_id, ["asha"], personal=True)
    assert homes.door.ownership(OTHER, patch.patch_id) == NOBODY


def test_dor3_a_removed_patch_keeps_no_owner_and_an_erased_home_no_people(homes: Homes) -> None:
    patch = homes.pair()
    homes.pair(member="asha")
    homes.door.set_ownership(HOME, patch.patch_id, ["asha"], personal=True)
    assert homes.door.remove(HOME, patch.patch_id)
    assert homes.door.ownership(HOME, patch.patch_id) == NOBODY
    homes.pair(OTHER, member="ravi")
    homes.door.erase_home(HOME)
    with pytest.raises(StorageError):
        homes.door.ownership(HOME, patch.patch_id)
    assert homes.door.people(HOME) == ()
    assert homes.door.people(OTHER) == ("ravi",)


def _pairing_fails(homes: Homes, monkeypatch: pytest.MonkeyPatch, member: str) -> None:
    """Pair while the last write of a pairing, its key, can't be saved."""
    save = homes.records.put_kv

    def full(home_id: str, namespace: str, key: str, value: str) -> None:
        if namespace == "token_index":
            raise StorageFullError("full")
        save(home_id, namespace, key, value)

    with monkeypatch.context() as patched:
        patched.setattr(homes.records, "put_kv", full)
        with pytest.raises(FrontDoorUnavailableError):
            homes.pair(member=member)


def _restarted(homes: Homes) -> FrontDoor:
    return FrontDoor(homes.records, FakeClock(100.0))


def test_dor1_a_phone_that_never_finished_pairing_names_nobody(
    homes: Homes, monkeypatch: pytest.MonkeyPatch
) -> None:
    patch = homes.pair()
    _pairing_fails(homes, monkeypatch, "asha")
    assert _restarted(homes).people(HOME) == ()
    with pytest.raises(OwnerError):
        _restarted(homes).set_ownership(HOME, patch.patch_id, ["asha"], personal=True)
    homes.pair(member="asha")
    _pairing_fails(homes, monkeypatch, "asha")
    assert _restarted(homes).people(HOME) == ("asha",)


def test_dor1_the_admin_of_an_older_home_can_be_given_a_patch(homes: Homes) -> None:
    """A home from the last release has an approver's key and no record of people."""
    patch = homes.pair()
    code = homes.door.issue_code(HOME, approver=True)
    paired = homes.door.pair(Pair(format="homie.pair/1", code=code, label="x", parts=["screen"]))
    raw = homes.records.get_kv(HOME, "patches", paired.patch_id)
    assert raw
    old = {k: v for k, v in json.loads(raw).items() if k not in ("role", "person")}
    homes.records.put_kv(HOME, "patches", paired.patch_id, json.dumps(old))
    homes.records.delete_kv(HOME, "people", "people")
    homes.pair(OTHER, member="ravi")
    assert _restarted(homes).people(HOME) == ("admin",)
    homes.door.set_ownership(HOME, patch.patch_id, ["admin"], personal=True)
    assert homes.door.ownership(HOME, patch.patch_id) == Ownership(personal=True, people=("admin",))


def test_dor3_somebody_whose_only_phone_was_removed_cannot_be_named(homes: Homes) -> None:
    patch, phone = homes.pair(), homes.pair(member="asha")
    assert homes.door.remove(HOME, phone.patch_id)
    assert homes.door.people(HOME) == ()
    with pytest.raises(OwnerError):
        homes.door.set_ownership(HOME, patch.patch_id, ["asha"], personal=True)


@pytest.mark.parametrize("lost", ["key", "patch"])
def test_dor3_what_a_half_undone_pairing_leaves_behind_names_nobody(
    homes: Homes, lost: str
) -> None:
    phone = homes.pair(member="asha")
    raw = homes.records.get_kv(HOME, "patches", phone.patch_id)
    assert raw
    if lost == "key":
        homes.records.delete_kv("_system", "token_index", json.loads(raw)["digest"])
    else:
        homes.records.delete_kv(HOME, "patches", phone.patch_id)
    assert homes.door.people(HOME) == ()

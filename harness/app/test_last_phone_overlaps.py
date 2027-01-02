"""Nobody keeps a patch after their last phone is removed, whatever overlaps or fails (DOR-3).

Each test runs another action, or fills the disk, at every single write of the first action.
"""

import contextlib
import itertools
import json
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from contracts.generated.homie_pair_1 import Pair
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.front_door.door import (
    FrontDoor,
    FrontDoorUnavailableError,
    UnauthorizedError,
    VerifiedCaller,
)
from harness.front_door.owners import OwnerError, Ownership
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageFullError
from harness.ports.storage import PutIfRequest
from harness.records.service import RecordsService

HOME, OTHER = "home-alpha", "home-beta"
KEY = "8" * 64


class _Disk(SqlCipherStore):
    """The real encrypted store, which can do something just before its nth write."""

    left = -1
    before: Callable[[], object] | None = None

    def _counted(self) -> None:
        self.left -= 1
        if self.before and self.left < 0:
            self.before()

    def put_kv(
        self, home_id: str, namespace: str, key: str, value: str, *, deadline_s: float
    ) -> None:
        self._counted()
        super().put_kv(home_id, namespace, key, value, deadline_s=deadline_s)

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        self._counted()
        return super().put_kv_if(home_id, request, deadline_s=deadline_s)

    def delete_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> bool:
        self._counted()
        return super().delete_kv(home_id, namespace, key, deadline_s=deadline_s)


@dataclass
class _Opened:
    """The homes as another process, or a restart, would open them."""

    folder: Path

    def __post_init__(self) -> None:
        clock = FakeClock(100.0)
        self.disk = _Disk(self.folder, KEY)
        self.door = FrontDoor(RecordsService(self.disk, clock), clock)

    def pair(
        self,
        member: str = "",
        home: str = HOME,
        *,
        door: FrontDoor | None = None,
        label: str = "x",
    ) -> VerifiedCaller:
        door = door or self.door
        code = door.issue_code(home, member=member)
        message = Pair(format="homie.pair/1", code=code, label=label, parts=["screen"])
        return door.verify(door.pair(message).token)


@dataclass
class _Home(_Opened):
    """Asha's own patch and one she shares with Ravi, in two homes."""

    def __post_init__(self) -> None:
        super().__post_init__()
        self.owned: dict[str, tuple[str, str]] = {}
        self.phones: dict[str, str] = {}
        for home in (HOME, OTHER):
            phones = {name: self.pair(name, home).patch_id for name in ("asha", "ravi")}
            hers = self.pair(home=home, label="hers").patch_id
            shared = self.pair(home=home, label="shared").patch_id
            self.door.set_ownership(home, hers, ["asha"], personal=True)
            self.door.set_ownership(home, shared, ["asha", "ravi"], personal=False)
            self.owned[home] = (hers, shared)
            self.phones = self.phones or phones

    def owners(self, home: str = HOME) -> tuple[Ownership, Ownership]:
        """Whose the two patches are, after a restart."""
        hers, shared = self.owned[home]
        door = _Opened(self.folder).door
        return door.ownership(home, hers), door.ownership(home, shared)


def _own(*people: str) -> Ownership:
    return Ownership(personal=True, people=people)


def _shared(*people: str) -> Ownership:
    return Ownership(personal=False, people=people)


def _at_every_write(
    folder: Path, first: Callable[[_Home], object], second: Callable[[_Home, FrontDoor], object]
) -> Iterator[_Home]:
    """A fresh home for each write of `first`, with `second` done in between by another process."""
    for nth in itertools.count():
        home = _Home(folder / str(nth))
        other = _Opened(home.folder).door
        done: list[object] = []

        def between(
            home: _Home = home, other: FrontDoor = other, done: list[object] = done
        ) -> None:
            home.disk.before = None
            done.append(second(home, other))

        home.disk.left, home.disk.before = nth, between
        first(home)
        if not done:
            assert nth > 0
            return
        yield home
        assert home.owners(OTHER) == (_own("asha"), _shared("asha", "ravi"))


def _by_itself(action: Callable[[_Home, FrontDoor], object]) -> Callable[[_Home], object]:
    """The action at the front door whose writes are counted."""
    return lambda home: action(home, home.door)


def test_dor3_the_last_two_phones_removed_together_leave_no_name(tmp_path: Path) -> None:
    spare: dict[Path, str] = {}

    def first(home: _Home) -> None:
        spare[home.folder] = _Opened(home.folder).pair("asha").patch_id
        assert home.door.remove(HOME, home.phones["asha"])

    def second(home: _Home, door: FrontDoor) -> None:
        assert door.remove(HOME, spare[home.folder])

    for home in _at_every_write(tmp_path, first, second):
        assert _Opened(home.folder).door.people(HOME) == ("ravi",)
        assert home.owners() == (_own(), _shared("ravi"))
        _Opened(home.folder).pair("asha")
        assert home.owners() == (_own(), _shared("ravi"))


def test_dor3_two_people_removed_together_both_leave_a_shared_patch(tmp_path: Path) -> None:
    def first(home: _Home) -> None:
        assert home.door.remove(HOME, home.phones["asha"])

    def second(home: _Home, door: FrontDoor) -> None:
        assert door.remove(HOME, home.phones["ravi"])

    for home in _at_every_write(tmp_path, first, second):
        assert _Opened(home.folder).door.people(HOME) == ()
        assert home.owners() == (_own(), _shared())
        for name in ("asha", "ravi"):
            _Opened(home.folder).pair(name)
        assert home.owners() == (_own(), _shared())


def test_dor3_a_patch_given_while_the_last_phone_is_removed_is_not_theirs(tmp_path: Path) -> None:
    def give(home: _Home, door: FrontDoor) -> None:
        # Refused when she is already gone.
        with contextlib.suppress(OwnerError):
            door.set_ownership(HOME, home.owned[HOME][1], ["asha"], personal=True)

    def remove(home: _Home, door: FrontDoor) -> None:
        assert door.remove(HOME, home.phones["asha"])

    def names(home: _Home) -> list[str]:
        return [name for owner in home.owners() for name in owner.people]

    for first, second in ((give, remove), (remove, give)):
        for home in _at_every_write(tmp_path / first.__name__, _by_itself(first), second):
            assert "asha" not in names(home)
            _Opened(home.folder).pair("asha")
            assert "asha" not in names(home)


def test_dor3_a_phone_paired_while_another_is_removed_is_never_lost(tmp_path: Path) -> None:
    alone: dict[Path, bool] = {}

    def remove(home: _Home, door: FrontDoor) -> None:
        assert door.remove(HOME, home.phones["asha"])
        alone[home.folder] = "asha" not in door.people(HOME)

    def pair(home: _Home, door: FrontDoor) -> None:
        home.pair("asha", door=door)

    for first, second in ((pair, remove), (remove, pair)):
        for home in _at_every_write(tmp_path / first.__name__, _by_itself(first), second):
            assert _Opened(home.folder).door.people(HOME) == ("asha", "ravi")
            kept = (_own("asha"), _shared("asha", "ravi"))
            # Once the home was without her, a phone that finishes later brings nothing back.
            allowed = [(_own(), _shared("ravi"))] + ([] if alone[home.folder] else [kept])
            assert home.owners() in allowed


def test_dor3_a_removal_that_fails_half_way_never_splits_what_somebody_keeps(
    tmp_path: Path,
) -> None:
    def full() -> None:
        raise StorageFullError("full")

    for nth in itertools.count():
        home = _Home(tmp_path / str(nth))
        home.disk.left, home.disk.before = nth, full
        try:
            home.door.remove(HOME, home.phones["asha"])
        except StorageFullError:
            after = _Opened(home.folder)
            if after.door.has(HOME, home.phones["asha"]):
                assert home.owners() == (_own("asha"), _shared("asha", "ravi"))
            else:
                assert home.owners() == (_own(), _shared("ravi"))
            assert after.door.remove(HOME, home.phones["asha"])
            assert after.door.people(HOME) == ("ravi",)
            assert home.owners() == (_own(), _shared("ravi"))
            assert home.owners(OTHER) == (_own("asha"), _shared("asha", "ravi"))
        else:
            assert nth > 0
            return


def test_dor3_an_old_update_cannot_restore_a_removal(tmp_path: Path) -> None:
    first = _Opened(tmp_path)
    phone = first.pair("asha")
    personal = first.pair()
    first.door.set_ownership(HOME, personal.patch_id, ["asha"], personal=True)
    second = _Opened(tmp_path)

    def interrupt() -> None:
        second.disk.left = 1

        def full() -> None:
            raise StorageFullError("full")

        second.disk.before = full
        with contextlib.suppress(StorageFullError):
            second.door.remove(HOME, phone.patch_id)

    first.disk.before = interrupt
    with pytest.raises(UnauthorizedError):
        first.door.update_parts(phone, ["screen"])
    assert _Opened(tmp_path).door.ownership(HOME, personal.patch_id) == _own()


def test_dor3_two_updates_at_once_never_turn_a_paired_phone_away(tmp_path: Path) -> None:
    first, second = _Opened(tmp_path), _Opened(tmp_path)
    phone = first.pair("asha")

    def beside() -> None:
        first.disk.before = None
        second.door.update_parts(phone, ["mic"])

    first.disk.before = beside
    assert first.door.update_parts(phone, ["screen", "light"]).parts == ("screen", "light")
    saved = first.disk.get_kv(HOME, "patches", phone.patch_id, deadline_s=1.0)
    assert saved
    assert json.loads(saved)["parts"] == ["screen", "light"]


def test_dor3_an_update_that_is_always_beaten_says_so_and_does_not_call_the_phone_unknown(
    tmp_path: Path,
) -> None:
    first, second = _Opened(tmp_path), _Opened(tmp_path)
    phone = first.pair("asha")
    turn = itertools.count()
    first.disk.before = lambda: second.door.update_parts(phone, [f"part-{next(turn)}"])
    with pytest.raises(FrontDoorUnavailableError):
        first.door.update_parts(phone, ["screen"])
    assert first.door.people(HOME) == ("asha",)

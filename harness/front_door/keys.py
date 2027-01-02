"""The keys of each home, in one value, so that changes made at the same moment have one order."""

import json
import threading
from collections.abc import Callable, Mapping, Sequence
from typing import cast

from harness.ports.errors import StorageError
from harness.records.service import RecordsService

SYSTEM_HOME = "_system"
KEY_LIST = "token_index"
HOME_KEYS = "home_keys"
_TRIES = 20

Keys = dict[str, str | None]
"""Each key of a home with its membership, or None until its pairing is finished.

All phones that one person has without a gap share a membership: the first one's key. So it ends
with their last phone, and somebody who is paired again later gets another one.
"""


class HomeKeys:
    """Which keys a home has. The list is written only over the list that was read."""

    def __init__(self, records: RecordsService) -> None:
        self._records = records
        # In one process changes take turns, so they rarely have to try again.
        self._turn = threading.Lock()

    def read(self, home_id: str) -> Keys:
        """Every key of a home, also of a pairing that never finished."""
        return self._parsed(self._records.get_kv(SYSTEM_HOME, HOME_KEYS, home_id))

    @staticmethod
    def _parsed(raw: str | None) -> Keys:
        stored: object = json.loads(raw or "{}")
        if isinstance(stored, list):
            # The last release kept a plain list: each key in it is a membership of its own.
            return {key: key for key in cast("list[str]", stored)}
        return cast("Keys", stored)

    def _change(self, home_id: str, change: Callable[[Keys], Keys]) -> None:
        with self._turn:
            for _ in range(_TRIES):
                raw = self._records.get_kv(SYSTEM_HOME, HOME_KEYS, home_id)
                wanted = json.dumps(change(self._parsed(raw)))
                if self._records.put_kv_if(SYSTEM_HOME, HOME_KEYS, home_id, raw, wanted):
                    return
        raise StorageError(f"the home's keys kept changing; {_TRIES} tries, nothing changed")

    def begin(self, home_id: str, digest: str) -> None:
        """List a key before it is saved, so that erasing the home always finds it.

        A home with no list gets one with its first key.
        """
        self._change(home_id, lambda keys: {**keys, digest: None})

    def finish(
        self, home_id: str, digest: str, of_same_person: Callable[[Keys], Mapping[str, str]]
    ) -> None:
        """The key counts from now on, with the membership its person has at this moment."""

        def joined(keys: Keys) -> Keys:
            same = of_same_person(keys)
            return {**keys, digest: min(same.values(), default=digest)}

        self._change(home_id, joined)

    def drop(self, home_id: str, digest: str) -> None:
        """The home no longer has this key."""
        self._change(home_id, lambda keys: {k: v for k, v in keys.items() if k != digest})

    def undo(self, home_id: str, digest: str, *, was_empty: bool) -> None:
        """Take back a pairing that failed, and the list if the home had none before."""
        self.drop(home_id, digest)
        if was_empty and not self.read(home_id):
            self._records.delete_kv(SYSTEM_HOME, HOME_KEYS, home_id)

    def forget_all(self, home_id: str) -> None:
        """Remove every key of a home that is being erased."""
        with self._turn:
            for digest in self.read(home_id):
                self._records.delete_kv(SYSTEM_HOME, KEY_LIST, digest)
            self._records.delete_kv(SYSTEM_HOME, HOME_KEYS, home_id)


def unique_suffix(patch_id: str, peer_ids: Sequence[str]) -> str:
    """Return the shortest >=4-char suffix of ``patch_id`` unique among ``peer_ids`` (019 R1)."""
    mine = patch_id.removeprefix("patch-")
    others = [pid.removeprefix("patch-") for pid in peer_ids if pid != patch_id]
    return next(
        (mine[:w] for w in range(4, len(mine)) if all(not o.startswith(mine[:w]) for o in others)),
        mine,
    )

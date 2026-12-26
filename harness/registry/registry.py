"""Item registry: install, enable/disable, integrity check, and patch capability matching."""

import hashlib
import json
import threading
import uuid
from dataclasses import dataclass

from contracts.generated.homie_item_1 import Item
from harness.ports.errors import StorageError
from harness.ports.storage import StoredEntry
from harness.records.service import RecordsService

# Which items a home has is kept as one entry per install in this collection, so two
# processes never overwrite each other's change: the store adds each entry in one write.
# Items name at most 64 characters for a collection they touch, so none can name this one.
_MEMBERS = "registry/installed-items: a name longer than the 64 characters any item may give"
_REMOVED = "removed:"
# The previous version listed every item in one value; it is read until it is carried over.
_OLD_INDEX = ("registry_index", "items")
_RECORDS = "registry"
_SWITCHES = "registry_switch"


class RegistryBusyError(StorageError):
    """Other registries kept changing the home's list of items, so this change was not made."""


@dataclass
class _Entry:
    item: Item
    digest: str
    enabled: bool
    ask_each_time: bool
    install_id: str


@dataclass(frozen=True)
class _Members:
    """What the store says a home has installed."""

    listed: frozenset[str]
    entries: dict[str, list[StoredEntry]]
    old_index: bool
    only_in_old_index: tuple[str, ...]


# Changes in one process take turns; across processes each write is the store's own step
# and no change rewrites what another one wrote.
_CHANGES = threading.Lock()


class Registry:
    """Per-home registry of installable items (REG-1..5).

    Nothing is cached: each call reads what is stored, so every registry on the
    same store sees the others' changes.
    """

    def __init__(self, records: RecordsService) -> None:
        self._records = records

    @staticmethod
    def _digest(item: Item) -> str:
        canonical = json.dumps(item.model_dump(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def _members(self, home_id: str) -> _Members:
        # The old index is read first: once it is gone, every item it listed has an entry.
        raw_index = self._records.get_kv(home_id, *_OLD_INDEX)
        entries: dict[str, list[StoredEntry]] = {}
        for entry in self._records.read(home_id, _MEMBERS):
            entries.setdefault(entry.value.removeprefix(_REMOVED), []).append(entry)
        old = [] if raw_index is None else [str(item_id) for item_id in json.loads(raw_index)]
        only_old = tuple(sorted({item_id for item_id in old if item_id not in entries}))
        live = {item_id for item_id, found in entries.items() if _live(item_id, found)}
        return _Members(frozenset(live.union(only_old)), entries, raw_index is not None, only_old)

    def _list(self, home_id: str, item_id: str, count: int) -> str:
        """Add the entry that lists an item; a repeat of the same install adds nothing."""
        receipt = f"registry:{item_id}:{count}"
        out = self._records.add(home_id, _MEMBERS, item_id, dedupe=False, receipt_id=receipt)
        return out.entry_id

    def _carry_over(self, home_id: str, members: _Members) -> dict[str, str]:
        """Give each item listed only in the old index an entry of its own, then delete it."""
        carried = {
            item_id: self._list(home_id, item_id, 0) for item_id in members.only_in_old_index
        }
        if members.old_index:
            self._records.delete_kv(home_id, *_OLD_INDEX)
        return carried

    def _entry(self, home_id: str, item_id: str) -> _Entry | None:
        if item_id not in self._members(home_id).listed:
            return None
        return self._load(home_id, item_id)

    def _load(self, home_id: str, item_id: str) -> _Entry | None:
        raw = self._records.get_kv(home_id, _RECORDS, item_id)
        if raw is None:
            return None
        data = json.loads(raw)
        install_id = str(data.get("install_id", ""))
        enabled = bool(data["enabled"])
        raw_switch = self._records.get_kv(home_id, _SWITCHES, item_id)
        if raw_switch is not None:
            switch = json.loads(raw_switch)
            # A switch set for an earlier install of this item does not carry over (REG-1).
            if switch["install_id"] == install_id:
                enabled = bool(switch["on"])
        return _Entry(
            item=Item.model_validate(data["item"]),
            digest=str(data["digest"]),
            enabled=enabled,
            ask_each_time=bool(data["ask_each_time"]),
            install_id=install_id,
        )

    def install(self, home_id: str, item: Item) -> str:
        """Store the item for the home, switched off, and return its digest.

        The item's record is written first under a new install id, so no earlier switch
        applies to it; an item not yet listed becomes visible only with its entry.
        """
        digest = self._digest(item)
        record = {
            "item": item.model_dump(),
            "digest": digest,
            "enabled": False,
            "ask_each_time": item.kind == "mcp",
            "install_id": uuid.uuid4().hex,
        }
        with _CHANGES:
            members = self._members(home_id)
            self._records.put_kv(home_id, _RECORDS, item.id, json.dumps(record))
            if item.id not in members.listed:
                self._carry_over(home_id, members)
                self._list(home_id, item.id, len(members.entries.get(item.id, [])))
        return digest

    def _switch(self, home_id: str, item_id: str, *, enabled: bool) -> bool:
        with _CHANGES:
            entry = self._entry(home_id, item_id)
            if entry is None:
                return False
            switch = {"install_id": entry.install_id, "on": enabled}
            self._records.put_kv(home_id, _SWITCHES, item_id, json.dumps(switch))
            return True

    def switch_on(self, home_id: str, item_id: str) -> bool:
        """Turn the item on for the home; return False if it is not installed."""
        return self._switch(home_id, item_id, enabled=True)

    def switch_off(self, home_id: str, item_id: str) -> bool:
        """Turn the item off for the home; return False if it is not installed."""
        return self._switch(home_id, item_id, enabled=False)

    def verify_integrity(self, home_id: str, item: Item) -> bool:
        """Return True only if the item matches its installed digest, switching it off otherwise."""
        entry = self._entry(home_id, item.id)
        if entry is None:
            return False
        if self._digest(item) != entry.digest:
            self.switch_off(home_id, item.id)
            return False
        return True

    def remove(self, home_id: str, item_id: str) -> bool:
        """Take the item out of the home; return False if it was not installed."""
        with _CHANGES:
            members = self._members(home_id)
            if item_id not in members.listed:
                return False
            carried = self._carry_over(home_id, members)
            found = members.entries.get(item_id, [])
            # An item lists by its own entry, or by the one just carried over from the old index.
            listing = [e.entry_id for e in found if e.value == item_id] or [carried[item_id]]
            # One edit commits the removal; the record stays and is replaced on reinstall.
            for entry_id in listing:
                self._records.edit(home_id, _MEMBERS, entry_id, _REMOVED + item_id)
            return True

    def is_enabled(self, home_id: str, item_id: str) -> bool:
        """Return True only if the item is installed and switched on for the home."""
        entry = self._entry(home_id, item_id)
        return entry is not None and entry.enabled

    def requires_ask(self, home_id: str, item_id: str) -> bool:
        """Return True if each use of the item needs the person's approval."""
        entry = self._entry(home_id, item_id)
        return entry is not None and entry.ask_each_time

    def digest(self, home_id: str, item_id: str) -> str:
        """Return the digest the item was installed with, or "" if it is not installed."""
        entry = self._entry(home_id, item_id)
        return "" if entry is None else entry.digest

    def find(self, home_id: str, item_id: str) -> Item | None:
        """Return the unchanged installed item, or switch a changed one off and return None."""
        entry = self._entry(home_id, item_id)
        if entry is None:
            return None
        if self._digest(entry.item) != entry.digest:
            self.switch_off(home_id, item_id)
            return None
        return entry.item

    def offered_on(self, home_id: str, working_parts: tuple[str, ...]) -> list[Item]:
        """Return the switched-on items whose needed parts the patch has working."""
        parts = set(working_parts)
        listed = sorted(self._members(home_id).listed)
        return [
            entry.item
            for entry in (self._load(home_id, item_id) for item_id in listed)
            if entry is not None and entry.enabled and set(entry.item.needs_parts).issubset(parts)
        ]


def _live(item_id: str, entries: list[StoredEntry]) -> bool:
    return any(entry.value == item_id for entry in entries)

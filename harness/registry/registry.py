"""Item registry: install, enable/disable, integrity check, and patch capability matching."""

import hashlib
import json
import threading
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import cast

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.ports.errors import StorageError
from harness.records.service import RecordsService

# Which items a home has is one value, written only over the value read (put_kv_if): a
# change that finds another registry wrote first reads again and merges itself in.
_INDEX = ("registry_index", "items")
_INDEX_FORMAT = 2
_TRIES = 20
# The first version wrote the same value as a plain list; the version after it listed each
# install as an entry in this collection, which no item may name (longer than 64 characters),
# and left no index. Those entries are read only where the log shows that version wrote one.
_OLD_MEMBERS = "registry/installed-items: a name longer than the 64 characters any item may give"
_OLD_MEMBERS_LOG = f"collection={_OLD_MEMBERS} result="
_REMOVED = "removed:"
_RECORDS = "registry"
_SWITCHES = "registry_switch"


class RegistryBusyError(StorageError):
    """Other registries kept changing the home's list of items, so this change was not made."""


class AmbiguousItemError(ValueError):
    """An item that gives two abilities one ID, so nobody can tell which one is meant."""


def _names_two_alike(item: Item) -> bool:
    return len({a.id for a in item.abilities}) != len(item.abilities)


def ability_of(item: Item, ability_id: str) -> ItemAbilitiesItem | None:
    """The one ability an ID names, the same for everybody who asks.

    None for an ID the item doesn't have, and for any ID of an item that gives two abilities
    one ID: it can't be installed now, but an earlier version may have stored it (REG-3).
    """
    if _names_two_alike(item):
        return None
    return next((a for a in item.abilities if a.id == ability_id), None)


def runs_if_chosen(ability: ItemAbilitiesItem) -> bool:
    """The only change the admin may let run unasked: at home, and one that can be undone.

    Anything that leaves the home, or doesn't say, needs a yes from a person (R11).
    """
    return (
        ability.action == "tool.call"
        and ability.about == "home"
        and ability.effect == "changes"
        and ability.undo == "yes"
        and ability.leaves == "no"
        and not ability.receiver
    )


@dataclass
class _Entry:
    item: Item
    digest: str
    raw_digest: str
    raw_record: str
    enabled: bool
    ask_each_time: bool
    install_id: str
    listing: str


@dataclass(frozen=True)
class _Index:
    """The items a home lists, and the stored value a change must write over.

    Each has the ID of its listing, new each time the item comes to the list. It is empty for one
    that an earlier version listed. A choice counts only for the listing it was made in (REG-3).
    """

    listed: Mapping[str, str]
    raw: str | None


# Changes in one process take turns, so they rarely have to try again; across processes the
# index is written only over what was read.
_CHANGES = threading.Lock()


class Registry:
    """Per-home registry of installable items (REG-1..5).

    Nothing is cached: each call reads what is stored, so every registry on the
    same store sees the others' changes.
    """

    def __init__(self, records: RecordsService) -> None:
        self._records = records

    @staticmethod
    def _raw_digest(payload: object) -> str:
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @classmethod
    def _digest(cls, item: Item) -> str:
        return cls._raw_digest(item.model_dump())

    def _index(self, home_id: str) -> _Index:
        raw = self._records.get_kv(home_id, *_INDEX)
        stored: object = None if raw is None else json.loads(raw)
        if isinstance(stored, dict):
            index = cast("dict[str, object]", stored)
            ids = cast("dict[str, str]", index.get("listings", {}))
            items = cast("list[str]", index["items"])
            return _Index({str(i): str(ids.get(i, "")) for i in items}, raw)
        if isinstance(stored, list):
            # The collection version deleted a plain index before any removal, so one still
            # here lists exactly what is installed.
            return _Index({str(i): "" for i in cast("list[str]", stored)}, raw)
        return _Index(dict.fromkeys(self._old_members(home_id), ""), None)

    def _old_members(self, home_id: str) -> frozenset[str]:
        """The items the collection version listed, if its log shows it listed any."""
        logged = (
            e.detail.startswith(_OLD_MEMBERS_LOG) for e in self._records.audit_events(home_id)
        )
        if not any(logged):
            return frozenset()
        values: dict[str, set[str]] = {}
        for entry in self._records.read(home_id, _OLD_MEMBERS):
            values.setdefault(entry.value.removeprefix(_REMOVED), set()).add(entry.value)
        return frozenset(item_id for item_id, found in values.items() if item_id in found)

    def _change_index(
        self, home_id: str, change: Callable[[Mapping[str, str]], dict[str, str]]
    ) -> Mapping[str, str]:
        """Apply change to the stored index, again over each newer value; return what it read."""
        for _ in range(_TRIES):
            index = self._index(home_id)
            listed = change(index.listed)
            if listed == index.listed:
                return index.listed
            stored = {"format": _INDEX_FORMAT, "items": sorted(listed), "listings": listed}
            value = json.dumps(stored, sort_keys=True)
            if self._records.put_kv_if(home_id, *_INDEX, index.raw, value):
                return index.listed
        raise RegistryBusyError(f"the item list kept changing; {_TRIES} tries, nothing changed")

    def _entry(self, home_id: str, item_id: str) -> _Entry | None:
        listed = self._index(home_id).listed
        return self._load(home_id, item_id, listed[item_id]) if item_id in listed else None

    def _load(self, home_id: str, item_id: str, listing: str) -> _Entry | None:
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
        raw_item = data["item"]
        item = Item.model_validate(raw_item)
        return _Entry(
            item=item,
            digest=str(data["digest"]),
            raw_digest=self._raw_digest(raw_item),
            raw_record=raw,
            enabled=enabled,
            # Taken from the kind, which the digest covers, never from a stored flag (REG-3).
            ask_each_time=item.kind == "mcp",
            install_id=install_id,
            listing=listing,
        )

    def install(self, home_id: str, item: Item) -> str:
        """Store the item for the home, switched off, and return its digest.

        The item's record is written first under a new install id, so no earlier switch
        applies to it; an item not yet listed becomes visible only when the index lists it.
        An item with two abilities of one ID is refused and nothing changes (REG-3).
        """
        if _names_two_alike(item):
            raise AmbiguousItemError(f"{item.id} gives two abilities one ID")
        digest = self._digest(item)
        record: dict[str, object] = {
            "item": item.model_dump(),
            "digest": digest,
            "enabled": False,
            "ask_each_time": item.kind == "mcp",
            "install_id": uuid.uuid4().hex,
        }
        new = uuid.uuid4().hex
        with _CHANGES:
            self._write_record(home_id, record | {"listing": new}, item.id)
            self._change_index(
                home_id, lambda listed: {**listed, item.id: listed.get(item.id, new)}
            )
        return digest

    def _write_record(self, home_id: str, record: dict[str, object], item_id: str) -> None:
        """Write an item's record, carrying the admin's choice over only for the same bytes.

        The record names the listing it was written under, or the one it is about to get.

        One write: a save that fails leaves the old record and its choice. A changed item, or
        one coming back after removal, is asked about again (REG-3).
        """
        for _ in range(_TRIES):
            before = self._records.get_kv(home_id, _RECORDS, item_id)
            listing = self._index(home_id).listed.get(item_id, "")
            if listing:
                record["listing"] = listing
            choice = self._chosen(before, str(record["digest"]), listing)
            if not choice:
                self._records.put_kv(home_id, _RECORDS, item_id, json.dumps(record))
                return
            kept = {"digest": record["digest"], "abilities": sorted(choice)}
            value = json.dumps(record | {"unasked": kept})
            # Written only over what was read, so a choice taken back meanwhile stays taken back.
            if self._records.put_kv_if(home_id, _RECORDS, item_id, before, value):
                return
        raise RegistryBusyError(f"the item kept changing; {_TRIES} tries, nothing changed")

    @staticmethod
    def _chosen(raw: str | None, digest: str, listing: str) -> set[str]:
        """The abilities a record says were chosen for this very digest, in this very listing."""
        if raw is None:
            return set()
        record = cast("dict[str, object]", json.loads(raw))
        stored = cast("dict[str, object]", record.get("unasked") or {})
        if not listing or (stored.get("digest"), record.get("listing")) != (digest, listing):
            return set()
        return {str(a) for a in cast("list[str]", stored["abilities"])}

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
        if entry is None or not self._intact(home_id, item.id, entry):
            return False
        if self._digest(item) != entry.digest:
            self.switch_off(home_id, item.id)
            return False
        return True

    def remove(self, home_id: str, item_id: str) -> bool:
        """Take the item out of the home; return False if it was not installed."""
        with _CHANGES:
            # One index write commits the removal, and ends the listing that any choice was made
            # in. The record stays, and is replaced on reinstall.
            return item_id in self._change_index(
                home_id, lambda listed: {i: at for i, at in listed.items() if i != item_id}
            )

    def is_enabled(self, home_id: str, item_id: str) -> bool:
        """Return True only if the item is installed and switched on for the home."""
        entry = self._entry(home_id, item_id)
        return entry is not None and entry.enabled and self._intact(home_id, item_id, entry)

    def choice_digest(self, home_id: str, item_id: str) -> str:
        """Identify both the content and the uninterrupted listing shown to the admin."""
        with _CHANGES:
            entry = self._entry(home_id, item_id)
            if entry is None:
                return ""
            if not entry.listing:
                self._give_listing(home_id, item_id)
                entry = self._entry(home_id, item_id)
                if entry is None:
                    return ""
            return self._raw_digest([entry.listing, entry.digest])

    def set_unasked(
        self, home_id: str, item_id: str, ability_id: str, *, digest: str, unasked: bool
    ) -> bool:
        """Keep the admin's choice for an outside tool's change, or take it back.

        `digest` is the version the admin was shown. False if another is installed now, or if
        the ability is not one that may ever run unasked.
        """
        with _CHANGES:
            for _ in range(_TRIES):
                entry = self._entry(home_id, item_id)
                if entry is None or entry.item.kind != "mcp":
                    return False
                if digest != self._raw_digest([entry.listing, entry.digest]):
                    return False
                if entry.digest != self._digest(entry.item):
                    return False
                ability = ability_of(entry.item, ability_id)
                if unasked and (ability is None or not runs_if_chosen(ability)):
                    return False
                chosen = self._chosen(entry.raw_record, entry.digest, entry.listing)
                chosen = chosen | {ability_id} if unasked else chosen - {ability_id}
                record = json.loads(entry.raw_record)
                record["listing"] = entry.listing
                record["unasked"] = {"digest": entry.digest, "abilities": sorted(chosen)}
                # Written only over the record that was checked: a replacement wins.
                value = json.dumps(record)
                if self._records.put_kv_if(home_id, _RECORDS, item_id, entry.raw_record, value):
                    return True
        raise RegistryBusyError(f"the choice kept changing; {_TRIES} tries, nothing changed")

    def _give_listing(self, home_id: str, item_id: str) -> None:
        """Give an item that an earlier version listed the ID of a listing, if it is still there."""
        new = uuid.uuid4().hex
        self._change_index(
            home_id,
            lambda listed: {i: at or (new if i == item_id else "") for i, at in listed.items()},
        )

    def runs_unasked(self, home_id: str, item_id: str, ability_id: str) -> bool:
        """Return True if the admin chose to let this change run without asking (REG-3)."""
        entry = self._entry(home_id, item_id)
        if entry is None or not entry.enabled or not self._intact(home_id, item_id, entry):
            return False
        ability = ability_of(entry.item, ability_id)
        chosen = self._chosen(entry.raw_record, entry.digest, entry.listing)
        return ability is not None and ability_id in chosen and runs_if_chosen(ability)

    def requires_ask(self, home_id: str, item_id: str) -> bool:
        """Return True if each use of the item needs the person's approval."""
        entry = self._entry(home_id, item_id)
        return entry is not None and entry.ask_each_time

    def digest(self, home_id: str, item_id: str) -> str:
        """Return the digest the item was installed with, or "" if it is not installed."""
        entry = self._entry(home_id, item_id)
        if entry is None or not self._intact(home_id, item_id, entry):
            return ""
        return entry.digest

    def find(self, home_id: str, item_id: str) -> Item | None:
        """Return the unchanged installed item, or switch a changed one off and return None."""
        entry = self._entry(home_id, item_id)
        if entry is None or not self._intact(home_id, item_id, entry):
            return None
        return entry.item

    def _intact(self, home_id: str, item_id: str, entry: _Entry) -> bool:
        """Return True if the stored item matches its digest; switch a changed one off (REG-2).

        An item saved before optional fields were added to homie.item/1 keeps its exact stored
        bytes matching its stored digest; once validated, it is upgraded in place to the current
        canonical form without losing its enabled state (CON-12).
        """
        current = self._digest(entry.item)
        if current == entry.digest:
            return True
        if entry.raw_digest == entry.digest:
            data = json.loads(entry.raw_record)
            data["item"] = entry.item.model_dump()
            data["digest"] = current
            self._records.put_kv_if(home_id, _RECORDS, item_id, entry.raw_record, json.dumps(data))
            entry.digest = current
            return True
        self.switch_off(home_id, item_id)
        return False

    def offered_on(self, home_id: str, working_parts: tuple[str, ...]) -> list[Item]:
        """Return the switched-on items whose needed parts the patch has working."""
        parts = set(working_parts)
        listed = sorted(self._index(home_id).listed.items())
        return [
            entry.item
            for item_id, entry in ((i, self._load(home_id, i, at)) for i, at in listed)
            if entry is not None
            and entry.enabled
            and self._intact(home_id, item_id, entry)
            and set(entry.item.needs_parts).issubset(parts)
        ]

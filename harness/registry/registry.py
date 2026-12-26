"""Item registry: install, enable/disable, integrity check, and patch capability matching."""

import hashlib
import json
import threading
from dataclasses import dataclass

from contracts.generated.homie_item_1 import Item
from harness.records.service import RecordsService


@dataclass
class _Entry:
    item: Item
    digest: str
    enabled: bool
    ask_each_time: bool


# Every change reads the stored index and writes the merged result while holding
# this lock, so registries sharing a store in one process never write a stale index.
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

    def _index(self, home_id: str) -> set[str]:
        raw_index = self._records.get_kv(home_id, "registry_index", "items")
        return set() if raw_index is None else {str(item_id) for item_id in json.loads(raw_index)}

    def _entry(self, home_id: str, item_id: str) -> _Entry | None:
        if item_id not in self._index(home_id):
            return None
        return self._load(home_id, item_id)

    def _load(self, home_id: str, item_id: str) -> _Entry | None:
        raw = self._records.get_kv(home_id, "registry", item_id)
        if raw is None:
            return None
        data = json.loads(raw)
        return _Entry(
            item=Item.model_validate(data["item"]),
            digest=str(data["digest"]),
            enabled=bool(data["enabled"]),
            ask_each_time=bool(data["ask_each_time"]),
        )

    def _persist(self, home_id: str, item_id: str, entry: _Entry, listed: set[str]) -> None:
        """Write the item record, then the index only if membership changes.

        A record that the index does not list is never loaded, so a failure at
        either write leaves the stored state unchanged.
        """
        meta = json.dumps(
            {
                "item": entry.item.model_dump(),
                "digest": entry.digest,
                "enabled": entry.enabled,
                "ask_each_time": entry.ask_each_time,
            }
        )
        self._records.put_kv(home_id, "registry", item_id, meta)
        if item_id not in listed:
            self._write_index(home_id, listed | {item_id})

    def _write_index(self, home_id: str, item_ids: set[str]) -> None:
        self._records.put_kv(home_id, "registry_index", "items", json.dumps(sorted(item_ids)))

    def install(self, home_id: str, item: Item) -> str:
        """Store the item for the home, switched off, and return its digest."""
        digest = self._digest(item)
        entry = _Entry(
            item=item,
            digest=digest,
            enabled=False,
            ask_each_time=item.kind == "mcp",
        )
        with _CHANGES:
            self._persist(home_id, item.id, entry, self._index(home_id))
        return digest

    def _switch(self, home_id: str, item_id: str, *, enabled: bool) -> bool:
        with _CHANGES:
            listed = self._index(home_id)
            entry = self._load(home_id, item_id) if item_id in listed else None
            if entry is None:
                return False
            updated = _Entry(
                item=entry.item,
                digest=entry.digest,
                enabled=enabled,
                ask_each_time=entry.ask_each_time,
            )
            self._persist(home_id, item_id, updated, listed)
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
            listed = self._index(home_id)
            if item_id not in listed:
                return False
            # One write commits the removal; the unlisted record is never loaded and
            # is overwritten if the item is installed again.
            self._write_index(home_id, listed - {item_id})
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
        return [
            entry.item
            for entry in (self._load(home_id, item_id) for item_id in sorted(self._index(home_id)))
            if entry is not None and entry.enabled and set(entry.item.needs_parts).issubset(parts)
        ]

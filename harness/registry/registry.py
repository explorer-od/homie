"""Item registry: install, enable/disable, integrity check, and patch capability matching."""

import hashlib
import json
from dataclasses import dataclass

from contracts.generated.homie_item_1 import Item
from harness.records.service import RecordsService


@dataclass
class _Entry:
    item: Item
    digest: str
    enabled: bool
    ask_each_time: bool


class Registry:
    """Per-home registry of installable items (REG-1..5)."""

    def __init__(self, records: RecordsService) -> None:
        self._records = records
        self._homes: dict[str, dict[str, _Entry]] = {}

    @staticmethod
    def _digest(item: Item) -> str:
        canonical = json.dumps(item.model_dump(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def _home_map(self, home_id: str) -> dict[str, _Entry]:
        if home_id in self._homes:
            return self._homes[home_id]
        loaded: dict[str, _Entry] = {}
        raw_index = self._records.get_kv(home_id, "registry_index", "items")
        if raw_index is not None:
            for item_id in json.loads(raw_index):
                raw = self._records.get_kv(home_id, "registry", str(item_id))
                if raw is None:
                    continue
                data = json.loads(raw)
                item = Item.model_validate(data["item"])
                loaded[str(item_id)] = _Entry(
                    item=item,
                    digest=str(data["digest"]),
                    enabled=bool(data["enabled"]),
                    ask_each_time=bool(data["ask_each_time"]),
                )
        self._homes[home_id] = loaded
        return loaded

    def _persist(self, home_id: str, item_id: str, entry: _Entry, home: dict[str, _Entry]) -> None:
        """Write the item record, then the index only if membership changes.

        A record that the index does not list is never loaded, so a failure at
        either write leaves the stored state equal to the unchanged in-memory one.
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
        if item_id not in home:
            self._write_index(home_id, set(home) | {item_id})

    def _write_index(self, home_id: str, item_ids: set[str]) -> None:
        self._records.put_kv(home_id, "registry_index", "items", json.dumps(sorted(item_ids)))

    def install(self, home_id: str, item: Item) -> str:
        """Store the item for the home, switched off, and return its digest."""
        home = self._home_map(home_id)
        digest = self._digest(item)
        entry = _Entry(
            item=item,
            digest=digest,
            enabled=False,
            ask_each_time=item.kind == "mcp",
        )
        self._persist(home_id, item.id, entry, home)
        home[item.id] = entry
        return digest

    def switch_on(self, home_id: str, item_id: str) -> bool:
        """Turn the item on for the home; return False if it is not installed."""
        home = self._home_map(home_id)
        entry = home.get(item_id)
        if entry is None:
            return False
        updated = _Entry(
            item=entry.item,
            digest=entry.digest,
            enabled=True,
            ask_each_time=entry.ask_each_time,
        )
        self._persist(home_id, item_id, updated, home)
        home[item_id] = updated
        return True

    def switch_off(self, home_id: str, item_id: str) -> bool:
        """Turn the item off for the home; return False if it is not installed."""
        home = self._home_map(home_id)
        entry = home.get(item_id)
        if entry is None:
            return False
        updated = _Entry(
            item=entry.item,
            digest=entry.digest,
            enabled=False,
            ask_each_time=entry.ask_each_time,
        )
        self._persist(home_id, item_id, updated, home)
        home[item_id] = updated
        return True

    def verify_integrity(self, home_id: str, item: Item) -> bool:
        """Return True only if the item matches its installed digest, switching it off otherwise."""
        home = self._home_map(home_id)
        entry = home.get(item.id)
        if entry is None:
            return False
        if self._digest(item) != entry.digest:
            self.switch_off(home_id, item.id)
            return False
        return True

    def remove(self, home_id: str, item_id: str) -> bool:
        """Take the item out of the home; return False if it was not installed."""
        home = self._home_map(home_id)
        if item_id not in home:
            return False
        # One write commits the removal; the unlisted record is never loaded and
        # is overwritten if the item is installed again.
        self._write_index(home_id, set(home) - {item_id})
        home.pop(item_id)
        return True

    def is_enabled(self, home_id: str, item_id: str) -> bool:
        """Return True only if the item is installed and switched on for the home."""
        entry = self._home_map(home_id).get(item_id)
        return entry is not None and entry.enabled

    def requires_ask(self, home_id: str, item_id: str) -> bool:
        """Return True if each use of the item needs the person's approval."""
        entry = self._home_map(home_id).get(item_id)
        return entry is not None and entry.ask_each_time

    def digest(self, home_id: str, item_id: str) -> str:
        """Return the digest the item was installed with, or "" if it is not installed."""
        entry = self._home_map(home_id).get(item_id)
        return "" if entry is None else entry.digest

    def find(self, home_id: str, item_id: str) -> Item | None:
        """Return the unchanged installed item, or switch a changed one off and return None."""
        entry = self._home_map(home_id).get(item_id)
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
            for entry in self._home_map(home_id).values()
            if entry.enabled and set(entry.item.needs_parts).issubset(parts)
        ]

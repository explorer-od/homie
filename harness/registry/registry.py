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

    def _persist(self, home_id: str, item_id: str, entry: _Entry, item_ids: set[str]) -> None:
        meta = json.dumps(
            {
                "item": entry.item.model_dump(),
                "digest": entry.digest,
                "enabled": entry.enabled,
                "ask_each_time": entry.ask_each_time,
            }
        )
        self._records.put_kv(home_id, "registry", item_id, meta)
        self._records.put_kv(home_id, "registry_index", "items", json.dumps(sorted(item_ids)))

    def install(self, home_id: str, item: Item) -> str:
        home = self._home_map(home_id)
        digest = self._digest(item)
        entry = _Entry(
            item=item,
            digest=digest,
            enabled=False,
            ask_each_time=item.kind == "mcp",
        )
        self._persist(home_id, item.id, entry, set(home) | {item.id})
        home[item.id] = entry
        return digest

    def switch_on(self, home_id: str, item_id: str) -> bool:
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
        self._persist(home_id, item_id, updated, set(home))
        home[item_id] = updated
        return True

    def switch_off(self, home_id: str, item_id: str) -> bool:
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
        self._persist(home_id, item_id, updated, set(home))
        home[item_id] = updated
        return True

    def verify_integrity(self, home_id: str, item: Item) -> bool:
        home = self._home_map(home_id)
        entry = home.get(item.id)
        if entry is None:
            return False
        if self._digest(item) != entry.digest:
            self.switch_off(home_id, item.id)
            return False
        return True

    def remove(self, home_id: str, item_id: str) -> bool:
        home = self._home_map(home_id)
        if item_id not in home:
            return False
        remaining = set(home) - {item_id}
        self._records.delete_kv(home_id, "registry", item_id)
        self._records.put_kv(home_id, "registry_index", "items", json.dumps(sorted(remaining)))
        home.pop(item_id, None)
        return True

    def is_enabled(self, home_id: str, item_id: str) -> bool:
        entry = self._home_map(home_id).get(item_id)
        return entry is not None and entry.enabled

    def requires_ask(self, home_id: str, item_id: str) -> bool:
        entry = self._home_map(home_id).get(item_id)
        return entry is not None and entry.ask_each_time

    def find(self, home_id: str, item_id: str) -> Item | None:
        entry = self._home_map(home_id).get(item_id)
        if entry is None:
            return None
        if self._digest(entry.item) != entry.digest:
            self.switch_off(home_id, item_id)
            return None
        return entry.item

    def offered_on(self, home_id: str, working_parts: tuple[str, ...]) -> list[Item]:
        parts = set(working_parts)
        return [
            entry.item
            for entry in self._home_map(home_id).values()
            if entry.enabled and set(entry.item.needs_parts).issubset(parts)
        ]

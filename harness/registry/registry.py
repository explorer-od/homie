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

    def _persist(self, home_id: str, item_id: str, entry: _Entry) -> None:
        meta = json.dumps(
            {
                "digest": entry.digest,
                "enabled": entry.enabled,
                "ask_each_time": entry.ask_each_time,
            }
        )
        self._records.put_kv(home_id, "registry", item_id, meta)

    def install(self, home_id: str, item: Item) -> str:
        digest = self._digest(item)
        entry = _Entry(
            item=item,
            digest=digest,
            enabled=False,
            ask_each_time=item.kind == "mcp",
        )
        self._homes.setdefault(home_id, {})[item.id] = entry
        self._persist(home_id, item.id, entry)
        return digest

    def switch_on(self, home_id: str, item_id: str) -> bool:
        entry = self._homes.get(home_id, {}).get(item_id)
        if entry is None:
            return False
        entry.enabled = True
        self._persist(home_id, item_id, entry)
        return True

    def switch_off(self, home_id: str, item_id: str) -> bool:
        entry = self._homes.get(home_id, {}).get(item_id)
        if entry is None:
            return False
        entry.enabled = False
        self._persist(home_id, item_id, entry)
        return True

    def verify_integrity(self, home_id: str, item: Item) -> bool:
        entry = self._homes.get(home_id, {}).get(item.id)
        if entry is None:
            return False
        if self._digest(item) != entry.digest:
            entry.enabled = False
            self._persist(home_id, item.id, entry)
            return False
        return True

    def remove(self, home_id: str, item_id: str) -> bool:
        removed = self._homes.get(home_id, {}).pop(item_id, None) is not None
        self._records.delete_kv(home_id, "registry", item_id)
        return removed

    def is_enabled(self, home_id: str, item_id: str) -> bool:
        entry = self._homes.get(home_id, {}).get(item_id)
        return entry is not None and entry.enabled

    def requires_ask(self, home_id: str, item_id: str) -> bool:
        entry = self._homes.get(home_id, {}).get(item_id)
        return entry is not None and entry.ask_each_time

    def find(self, home_id: str, item_id: str) -> Item | None:
        entry = self._homes.get(home_id, {}).get(item_id)
        return None if entry is None else entry.item

    def offered_on(self, home_id: str, working_parts: tuple[str, ...]) -> list[Item]:
        parts = set(working_parts)
        return [
            entry.item
            for entry in self._homes.get(home_id, {}).values()
            if entry.enabled and set(entry.item.needs_parts).issubset(parts)
        ]

"""Item registry: install, enable/disable, integrity check, and patch capability matching (stub)."""

from contracts.generated.homie_item_1 import Item
from harness.records.service import RecordsService


class Registry:
    """Per-home registry of installable items (stub)."""

    def __init__(self, records: RecordsService) -> None:
        self._records = records

    def install(self, home_id: str, item: Item) -> str:
        raise NotImplementedError

    def switch_on(self, home_id: str, item_id: str) -> bool:
        raise NotImplementedError

    def switch_off(self, home_id: str, item_id: str) -> bool:
        raise NotImplementedError

    def verify_integrity(self, home_id: str, item: Item) -> bool:
        raise NotImplementedError

    def remove(self, home_id: str, item_id: str) -> bool:
        raise NotImplementedError

    def is_enabled(self, home_id: str, item_id: str) -> bool:
        raise NotImplementedError

    def requires_ask(self, home_id: str, item_id: str) -> bool:
        raise NotImplementedError

    def find(self, home_id: str, item_id: str) -> Item | None:
        raise NotImplementedError

    def offered_on(self, home_id: str, working_parts: tuple[str, ...]) -> list[Item]:
        raise NotImplementedError

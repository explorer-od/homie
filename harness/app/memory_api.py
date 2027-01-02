"""Stub for red commit (008/T05)."""

from collections.abc import Mapping
from dataclasses import dataclass

from harness.front_door.door import FrontDoor
from harness.ports.clock import ClockPort
from harness.records.export_grants import ExportGrantStore
from harness.records.memory import MemoryStore
from harness.records.service import RecordsService


@dataclass(frozen=True)
class MemoryDeps:
    """Dependencies wired into MemoryService."""

    front_door: FrontDoor
    memory: MemoryStore
    export_grants: ExportGrantStore
    records: RecordsService
    clock: ClockPort
    provider_receiver: str = ""


class MemoryService:
    """Placeholder until 008/T05 green commit."""

    def __init__(self, deps: MemoryDeps) -> None:
        del deps

    def startup(self, homes: tuple[str, ...], *, system_home: str) -> None:
        """Stub."""
        del homes, system_home
        raise NotImplementedError

    def forget_home(self, home_id: str) -> None:
        """Stub."""
        del home_id
        raise NotImplementedError

    def handle(
        self, caller: object, action: str, body: Mapping[str, object]
    ) -> tuple[int, dict[str, object]]:
        """Stub."""
        del caller, action, body
        raise NotImplementedError

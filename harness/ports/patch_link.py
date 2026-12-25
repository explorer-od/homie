"""Patch link port and fake (stub for red commit)."""

from typing import Protocol

from contracts.generated.homie_answer_1 import Answer
from harness.ports.errors import PatchLinkError, PatchOfflineError, PortError, PortTimeoutError


class PatchLinkPort(Protocol):
    """Outbound connection to paired patches."""

    ERRORS: tuple[type[PortError], ...] = (PatchLinkError, PatchOfflineError, PortTimeoutError)

    def send_answer(self, patch_id: str, answer: Answer, *, deadline_s: float) -> None: ...

    def is_connected(self, patch_id: str, *, deadline_s: float) -> bool: ...


class FakePatchLink:
    """In-memory fake patch connection (stub)."""

    ERRORS: tuple[type[PortError], ...] = PatchLinkPort.ERRORS

    def __init__(self) -> None:
        self.connected: set[str] = set()
        self.sent: dict[str, list[Answer]] = {}
        self.fail_timeout = False

    def connect(self, patch_id: str) -> None:
        raise NotImplementedError

    def disconnect(self, patch_id: str) -> None:
        raise NotImplementedError

    def send_answer(self, patch_id: str, answer: Answer, *, deadline_s: float) -> None:
        raise NotImplementedError

    def is_connected(self, patch_id: str, *, deadline_s: float) -> bool:
        raise NotImplementedError

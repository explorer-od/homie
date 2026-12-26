"""Patch link port and in-memory fake (PRT-1, PRT-2)."""

from typing import Protocol

from contracts.generated.homie_answer_1 import Answer
from harness.ports.errors import PatchLinkError, PatchOfflineError, PortError, PortTimeoutError


class PatchLinkPort(Protocol):
    """Outbound connection to paired patches."""

    ERRORS: tuple[type[PortError], ...] = (PatchLinkError, PatchOfflineError, PortTimeoutError)

    def send_answer(self, patch_id: str, answer: Answer, *, deadline_s: float) -> None:
        """Deliver one answer to one connected patch, or raise PatchOfflineError."""
        ...

    def is_connected(self, patch_id: str, *, deadline_s: float) -> bool:
        """Tell whether the patch can be reached right now."""
        ...


class FakePatchLink:
    """In-memory fake patch connection."""

    ERRORS: tuple[type[PortError], ...] = PatchLinkPort.ERRORS

    def __init__(self) -> None:
        self.connected: set[str] = set()
        self.sent: dict[str, list[Answer]] = {}
        self.fail_timeout = False

    def connect(self, patch_id: str) -> None:
        """Mark a patch as connected so answers can reach it."""
        self.connected.add(patch_id)

    def disconnect(self, patch_id: str) -> None:
        """Mark a patch as gone; sending to it then fails with PatchOfflineError."""
        self.connected.discard(patch_id)

    def send_answer(self, patch_id: str, answer: Answer, *, deadline_s: float) -> None:
        """Deliver one answer to one connected patch, or raise PatchOfflineError."""
        if deadline_s <= 0 or self.fail_timeout:
            raise PortTimeoutError("patch link deadline exceeded")
        if patch_id not in self.connected:
            raise PatchOfflineError(f"patch {patch_id} is offline")
        self.sent.setdefault(patch_id, []).append(answer)

    def is_connected(self, patch_id: str, *, deadline_s: float) -> bool:
        """Tell whether the patch can be reached right now."""
        if deadline_s <= 0 or self.fail_timeout:
            raise PortTimeoutError("patch link deadline exceeded")
        return patch_id in self.connected

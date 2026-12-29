"""Phone page client stub (red: commit)."""
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal
from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval

ConnectionState = Literal["offline", "connecting", "online"]
Lasts = Literal["once", "until", "always"]

@dataclass(frozen=True)
class ApprovalChoice:
    """One person's answer to a pending approval."""
    decision: Literal["yes", "no"]
    lasts: Lasts = "once"
    until: int = 0
    claim: bool = False

@dataclass(frozen=True)
class ClientEvent:
    """Event emitted to the screen layer."""
    kind: Literal["state", "approval", "answer", "please_update", "error"]
    state: ConnectionState = "offline"
    approval: Approval | None = None
    answer: Answer | None = None
    detail: str = ""

class PhoneClient:
    """Stub."""
    def __init__(self, send: Callable[[dict[str, object]], None]) -> None:
        del send
        self.state: ConnectionState = "offline"
        self.token = ""
    def set_paired(self, patch_id: str, token: str) -> tuple[str, str]:
        """Stub."""
        del patch_id, token
        return ("", "")
    def set_state(self, state: ConnectionState) -> ClientEvent:
        """Stub."""
        del state
        return ClientEvent(kind="error")
    def approve(self, approval: Approval, choice: ApprovalChoice) -> bool:
        """Stub."""
        del approval, choice
        return False
    def receive(self, payload: dict[str, object]) -> ClientEvent:
        """Stub."""
        del payload
        return ClientEvent(kind="error")

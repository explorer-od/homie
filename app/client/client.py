"""Phone page client: pairing, socket state, one-shot approvals and unknown replies (CLI-1/2)."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from pydantic import ValidationError

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval

WS_PROTOCOL = "homie.v1"
WS_AUTH_PREFIX = "homie.token."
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
    """Event emitted to the screen layer without coupling the client to UI code."""

    kind: Literal["state", "approval", "answer", "please_update", "error"]
    state: ConnectionState = "offline"
    approval: Approval | None = None
    answer: Answer | None = None
    detail: str = ""


class PhoneClient:
    """Talks to Homie over pairing + WebSocket; keeps token in memory only (CLI-1, CLI-2, R10)."""

    def __init__(self, send: Callable[[dict[str, object]], None]) -> None:
        self._send = send
        self._state: ConnectionState = "offline"
        self._patch_id = ""
        self._token = ""
        self._sent_approvals: set[str] = set()

    @property
    def state(self) -> ConnectionState:
        """Current connection state."""
        return self._state

    @property
    def token(self) -> str:
        """In-memory bearer token from pairing, never persisted."""
        return self._token

    def set_paired(self, patch_id: str, token: str) -> tuple[str, str]:
        """Store credentials in memory only and return the WebSocket subprotocol pair."""
        self._patch_id = patch_id
        self._token = token
        self._sent_approvals.clear()
        return (WS_PROTOCOL, f"{WS_AUTH_PREFIX}{token}")

    def set_state(self, state: ConnectionState) -> ClientEvent:
        """Update connection state without retrying any previously sent approval."""
        self._state = state
        return ClientEvent(kind="state", state=state)

    def approve(self, approval: Approval, choice: ApprovalChoice) -> bool:
        """Send an approval at most once when online; refuse double-taps and offline taps."""
        if self._state != "online" or approval.approval_id in self._sent_approvals:
            return False
        self._sent_approvals.add(approval.approval_id)
        reply = approval.model_copy(
            update={
                "decision": choice.decision,
                "lasts": choice.lasts,
                "until": choice.until,
                "claim": choice.claim,
            }
        )
        self._send(reply.model_dump())
        return True

    def receive(self, payload: dict[str, object]) -> ClientEvent:
        """Handle one message from Homie; unknown formats yield 'please_update'."""
        fmt = str(payload.get("format", ""))
        if fmt == "homie.approval/1":
            return self._parse_approval(payload)
        if fmt == "homie.answer/1":
            return self._parse_answer(payload)
        return ClientEvent(kind="please_update", state=self._state, detail=fmt)

    def _parse_approval(self, payload: dict[str, object]) -> ClientEvent:
        try:
            approval = Approval.model_validate(payload)
        except ValidationError as exc:
            return ClientEvent(kind="error", state=self._state, detail=type(exc).__name__)
        return ClientEvent(kind="approval", state=self._state, approval=approval)

    def _parse_answer(self, payload: dict[str, object]) -> ClientEvent:
        try:
            answer = Answer.model_validate(payload)
        except ValidationError as exc:
            return ClientEvent(kind="error", state=self._state, detail=type(exc).__name__)
        return ClientEvent(kind="answer", state=self._state, answer=answer)

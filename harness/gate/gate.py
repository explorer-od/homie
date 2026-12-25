"""Permission gate: the sole authority that says yes, no, or ask (stub)."""

from dataclasses import dataclass
from typing import Literal

from harness.registry.registry import Registry

Verdict = Literal["yes", "no", "ask"]


@dataclass(frozen=True)
class GateRequest:
    """Verified inputs for a single gate decision."""

    home_id: str
    patch_parts: tuple[str, ...]
    item_id: str
    ability_id: str
    payload_digest: str
    now_s: float
    private: bool = False
    patch_shared: bool = True
    shared_this_answer: bool = False
    after_outside_text: bool = False
    approval_id: str = ""
    receiver: str = "home"


@dataclass(frozen=True)
class GateDecision:
    """Deterministic decision returned by the gate."""

    verdict: Verdict
    reason: str
    home_id: str
    item_id: str
    ability_id: str
    payload_digest: str
    decided_at: float


class Gate:
    """Deterministic permission gate (stub)."""

    def __init__(self, registry: Registry) -> None:
        self._registry = registry

    def issue_approval(
        self,
        home_id: str,
        receiver: str,
        payload_digest: str,
        *,
        expires_at: float,
    ) -> str:
        raise NotImplementedError

    def decide(self, request: GateRequest) -> GateDecision:
        raise NotImplementedError

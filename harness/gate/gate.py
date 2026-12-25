"""Permission gate: the sole authority that says yes, no, or ask (GATE-1..7)."""

import secrets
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


@dataclass
class _Approval:
    home_id: str
    receiver: str
    payload_digest: str
    expires_at: float
    used: bool = False


class Gate:
    """Deterministic permission gate."""

    def __init__(self, registry: Registry) -> None:
        self._registry = registry
        self._approvals: dict[str, _Approval] = {}

    def issue_approval(
        self,
        home_id: str,
        receiver: str,
        payload_digest: str,
        *,
        expires_at: float,
    ) -> str:
        approval_id = f"apr-{secrets.token_hex(6)}"
        self._approvals[approval_id] = _Approval(
            home_id=home_id,
            receiver=receiver,
            payload_digest=payload_digest,
            expires_at=expires_at,
        )
        return approval_id

    def _decision(self, req: GateRequest, verdict: Verdict, reason: str) -> GateDecision:
        return GateDecision(
            verdict=verdict,
            reason=reason,
            home_id=req.home_id,
            item_id=req.item_id,
            ability_id=req.ability_id,
            payload_digest=req.payload_digest,
            decided_at=req.now_s,
        )

    def _consume_approval(self, req: GateRequest) -> bool:
        approval = self._approvals.get(req.approval_id)
        if approval is None or approval.used:
            return False
        matches = (
            approval.home_id == req.home_id
            and approval.receiver == req.receiver
            and approval.payload_digest == req.payload_digest
            and req.now_s <= approval.expires_at
        )
        if not matches:
            return False
        approval.used = True
        return True

    def decide(self, request: GateRequest) -> GateDecision:
        item = self._registry.find(request.home_id, request.item_id)
        verdict: Verdict = "yes"
        reason = "allowed"
        if item is None or not self._registry.is_enabled(request.home_id, request.item_id):
            verdict, reason = "no", "not_allowed"
        elif item.forbidden_domains:
            verdict, reason = "no", "forbidden_domain"
        elif not set(item.needs_parts).issubset(set(request.patch_parts)):
            verdict, reason = "no", "missing_parts"
        elif not any(a.id == request.ability_id for a in item.abilities):
            verdict, reason = "no", "unknown_ability"
        elif request.private and request.patch_shared and not request.shared_this_answer:
            verdict, reason = "no", "private_to_phone"
        elif (
            request.after_outside_text
            or self._registry.requires_ask(request.home_id, request.item_id)
        ) and not self._consume_approval(request):
            verdict, reason = "ask", "needs_approval"
        return self._decision(request, verdict, reason)

"""Decide whether to allow, refuse or ask for an action (GATE-1..7)."""

import hashlib
import json
import secrets
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

from contracts.generated.homie_grant_1 import Grant
from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.wider import UNKNOWN, Answer, AskedFrom, Length
from harness.registry.registry import Registry, ability_of

Verdict = Literal["yes", "no", "ask"]
ToolEffect = Literal["looks", "changes", "forbidden"]
SAFE_ACTIONS = frozenset({"collection.add", "collection.list", "collection.undo", "tool.call"})


def compute_payload_digest(
    item_id: str, ability_id: str, value: str = "", target_receipt_id: str = ""
) -> str:
    """Compute a deterministic digest binding item, ability, value, and undo target."""
    raw = f"{item_id}\0{ability_id}\0{value}\0{target_receipt_id}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _sends_or_unknown(ability: ItemAbilitiesItem) -> bool:
    """Whether an ability could send something out, or says too little about itself.

    The core knows what its own list actions do. An outside tool has to state it: whose
    information it uses, whether it changes something, whether anything leaves the home
    and, for a change, whether it can be undone.
    """
    # A named receiver contradicts "nothing leaves", so it is treated as leaving.
    if ability.leaves == "yes" or ability.receiver:
        return True
    if ability.action != "tool.call":
        return False
    stays = ability.about == "home" and ability.leaves == "no"
    harmless = ability.effect == "looks" or (ability.effect == "changes" and ability.undo == "yes")
    return not (stays and harmless)


def item_digest(item: Item) -> str:
    """Digest of one item version, the same value the registry stores when it installs it."""
    canonical = json.dumps(item.model_dump(), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class GateRequest:
    """Verified inputs for a single gate decision."""

    home_id: str
    patch_parts: tuple[str, ...]
    item_id: str
    ability_id: str
    payload_digest: str
    now_s: float
    private: bool | None = None
    patch_shared: bool = True
    shared_this_answer: bool = False
    after_outside_text: bool | None = None
    approval_id: str = ""
    receiver: str = "home"
    # Defaults to False: callers must supply positive proof of a verified Homie inverse.
    homie_can_undo: bool = False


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
    decision_id: str = field(default="", compare=False)
    # The installed item the gate reviewed; a decision without one is refused by the runner.
    item_digest: str = ""


@dataclass(frozen=True)
class ApprovalGrant:
    """Exact scope of a single-use person approval (GATE-4)."""

    home_id: str
    item_id: str
    ability_id: str
    receiver: str
    payload_digest: str
    expires_at: float


@dataclass
class _Approval:
    grant: ApprovalGrant
    item_digest: str
    used: bool = False


class Gate:
    """Deterministic permission gate."""

    def __init__(
        self,
        registry: Registry,
        *,
        reviewed_tools: Mapping[tuple[str, str], ToolEffect] | None = None,
    ) -> None:
        self._registry = registry
        self._approvals: dict[str, _Approval] = {}
        self._reviewed_tools: dict[tuple[str, str], ToolEffect] = dict(reviewed_tools or {})

    def issue_approval(self, grant: ApprovalGrant) -> str:
        """Record a single-use approval for exactly this grant and return its id.

        The approval covers the item as installed now: a changed item installed later is not
        covered, so the person is asked again.
        """
        approval_id = f"apr-{secrets.token_hex(6)}"
        installed = self._registry.digest(grant.home_id, grant.item_id)
        self._approvals[approval_id] = _Approval(grant=grant, item_digest=installed)
        return approval_id

    def offers(
        self, person: str, request: GateRequest, asked_from: AskedFrom
    ) -> tuple[Length, ...]:
        """The lengths of yes this person may give here; none if they may not answer."""
        raise NotImplementedError("not implemented")

    def widen(self, request: GateRequest, asked_from: AskedFrom, answer: Answer) -> Grant | None:
        """The wider yes this answer makes, or None if it may not make one."""
        raise NotImplementedError("not implemented")

    def _decision(
        self, req: GateRequest, verdict: Verdict, reason: str, reviewed: str
    ) -> GateDecision:
        return GateDecision(
            verdict=verdict,
            reason=reason,
            home_id=req.home_id,
            item_id=req.item_id,
            ability_id=req.ability_id,
            payload_digest=req.payload_digest,
            decided_at=req.now_s,
            decision_id=f"dec-{secrets.token_hex(8)}",
            item_digest=reviewed,
        )

    def _consume_approval(self, req: GateRequest, reviewed: str) -> bool:
        approval = self._approvals.get(req.approval_id)
        if approval is None or approval.used:
            return False
        g = approval.grant
        matches = (
            g.home_id == req.home_id
            and g.item_id == req.item_id
            and g.ability_id == req.ability_id
            and g.receiver == req.receiver
            and g.payload_digest == req.payload_digest
            and req.now_s <= g.expires_at
            and approval.item_digest == reviewed
        )
        if not matches:
            return False
        approval.used = True
        return True

    def _classify_tool(self, ability: ItemAbilitiesItem) -> tuple[ToolEffect | None, str]:
        if ability.action != "tool.call":
            return None, ""
        classified = self._reviewed_tools.get((ability.connection, ability.tool))
        if classified is None:
            return None, "unclassified_tool"
        if classified == "forbidden":
            return classified, "forbidden_action"
        return classified, ""

    def _evaluate(self, request: GateRequest, item: Item | None) -> tuple[Verdict, str]:
        verdict: Verdict = "yes"
        reason = "allowed"
        if request.private is None or request.after_outside_text is None:
            return "no", "missing_fact"
        if item is None or not self._registry.is_enabled(request.home_id, request.item_id):
            return "no", "not_allowed"
        ability = ability_of(item, request.ability_id)
        if ability is None:
            return "no", "unknown_ability"
        classified, blocked = self._classify_tool(ability)
        if ability.action not in SAFE_ACTIONS:
            verdict, reason = "no", "forbidden_action"
        elif blocked:
            verdict, reason = "no", blocked
        elif not set(item.needs_parts).issubset(set(request.patch_parts)):
            verdict, reason = "no", "missing_parts"
        elif request.private and (
            not request.shared_this_answer
            if request.patch_shared
            # A patch set as theirs may save it but never reads it back.
            else ability.action == "collection.list"
        ):
            verdict, reason = "no", "private_to_phone"
        else:
            is_change = classified == "changes" or ability.effect == "changes"
            needs_yes = (
                request.after_outside_text
                or _sends_or_unknown(ability)
                or self._registry.requires_ask(request.home_id, request.item_id)
                or (ability.action == "tool.call" and is_change and not request.homie_can_undo)
            )
            if needs_yes and not self._consume_approval(request, item_digest(item)):
                verdict, reason = "ask", "needs_approval"
        return verdict, reason

    def decide(self, request: GateRequest, asked_from: AskedFrom = UNKNOWN) -> GateDecision:
        """Return yes, no or ask for the request, using up a matching approval at most once.

        The decision comes from one read of the item and names that version's digest; a yes or
        an ask for a version replaced while the gate was deciding becomes a no.
        """
        item = self._registry.find(request.home_id, request.item_id)
        reviewed = "" if item is None else item_digest(item)
        verdict, reason = self._evaluate(request, item)
        if verdict != "no" and reviewed != self._registry.digest(request.home_id, request.item_id):
            verdict, reason = "no", "changed_item"
        return self._decision(request, verdict, reason, reviewed)

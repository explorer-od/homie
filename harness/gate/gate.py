"""Decide whether to allow, refuse or ask for an action (GATE-1..7)."""

import hashlib
import json
import secrets
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

from contracts.generated.homie_grant_1 import Grant
from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.wider import (
    LAST_SECOND,
    UNKNOWN,
    Answer,
    AskedFrom,
    Length,
    is_current,
    leaves,
    may_answer,
    may_widen,
    says_enough,
)
from harness.registry.registry import Registry, ability_of, runs_if_chosen

Verdict = Literal["yes", "no", "ask"]
ToolEffect = Literal["looks", "changes", "forbidden"]
SAFE_ACTIONS = frozenset(
    {
        "collection.add",
        "collection.list",
        "collection.undo",
        "collection.remove",
        "collection.update",
        "collection.clear",
        "clock.now",
        "clock.schedule",
        "clock.list",
        "clock.cancel",
        "tool.call",
    }
)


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
        item = self._registry.find(request.home_id, request.item_id)
        if item is None or not self._registry.is_enabled(request.home_id, request.item_id):
            return ()
        ability = self._ability(item, request.ability_id)
        owners = asked_from.owners
        if ability is None or owners is None or not may_answer(person, owners):
            return ()
        if ability.action not in SAFE_ACTIONS or self._classify_tool(ability)[1]:
            return ()
        if may_widen(person, owners) and self._takes_wider_yes(request, asked_from, ability):
            return ("once", "until", "always")
        return ("once",)

    def widen(self, request: GateRequest, asked_from: AskedFrom, answer: Answer) -> Grant | None:
        """The wider yes this answer makes, or None if it may not make one.

        The grant names no home: whoever keeps it keeps it with the home's own records.
        """
        item = self._registry.find(request.home_id, request.item_id)
        ability = self._ability(item, request.ability_id)
        lasts, until = answer.lasts, answer.until
        if item is None or ability is None or lasts == "once":
            return None
        if lasts not in self.offers(answer.person, request, asked_from):
            return None
        if lasts == "until" and not request.now_s < until <= LAST_SECOND:
            return None
        sends = leaves(ability)
        if sends and not (asked_from.target_digest and request.receiver):
            return None
        return Grant(
            format="homie.grant/1",
            grant_id=f"grt-{secrets.token_hex(8)}",
            patch_id=asked_from.patch_id,
            item_id=request.item_id,
            item_digest=item_digest(item),
            target_digest=asked_from.target_digest if sends else "",
            ability_id=request.ability_id,
            receiver=request.receiver if sends else "",
            granted_by=answer.person,
            granted_at=int(request.now_s),
            ends_at=until if lasts == "until" else 0,
            stopped=False,
        )

    @staticmethod
    def _ability(item: Item | None, ability_id: str) -> ItemAbilitiesItem | None:
        return None if item is None else ability_of(item, ability_id)

    def _takes_wider_yes(
        self, request: GateRequest, asked_from: AskedFrom, ability: ItemAbilitiesItem
    ) -> bool:
        """Never after outside text, for another's private info, or irreversible outside writes."""
        if asked_from.owners is None or not asked_from.patch_id or not says_enough(ability):
            return False
        if ability.action in ("collection.clear", "collection.remove", "collection.update"):
            return False
        if ability.effect == "changes" and leaves(ability) and ability.undo != "yes":
            return False
        own = asked_from.owners.personal and not request.patch_shared
        return request.after_outside_text is False and (request.private is False or own)

    def _covered(self, req: GateRequest, asked_from: AskedFrom, item: Item) -> bool:
        """Whether a wider yes already says yes to exactly this (R5)."""
        owners = asked_from.owners
        ability = self._ability(item, req.ability_id)
        if ability is None or owners is None:
            return False
        if not self._takes_wider_yes(req, asked_from, ability):
            return False
        sends = leaves(ability)
        if sends and not asked_from.target_digest:
            return False
        wanted = (
            asked_from.patch_id,
            req.item_id,
            item_digest(item),
            req.ability_id,
            asked_from.target_digest if sends else "",
            req.receiver if sends else "",
        )
        return any(
            (g.patch_id, g.item_id, g.item_digest, g.ability_id, g.target_digest, g.receiver)
            == wanted
            and is_current(g, owners, req.now_s)
            for g in asked_from.grants
        )

    def _chosen_to_run(self, req: GateRequest, ability: ItemAbilitiesItem) -> bool:
        """Whether the admin let this change run unasked (R11)."""
        return (
            runs_if_chosen(ability)
            and req.private is False
            and req.after_outside_text is False
            and self._registry.runs_unasked(req.home_id, req.item_id, req.ability_id)
        )

    def _is_local_shared_list_read(
        self, req: GateRequest, item: Item, ability: ItemAbilitiesItem
    ) -> bool:
        """019 R7: Local, switched-on, non-private shared list read with no receiver."""
        return (
            ability.action == "collection.list"
            and bool(ability.collection)
            and ability.collection in item.collections
            and ability.about == "home"
            and ability.leaves != "yes"
            and not ability.receiver
            and req.receiver in ("", "home")
            and req.private is False
        )

    def _needs_yes(self, req: GateRequest, item: Item, ability: ItemAbilitiesItem) -> bool:
        if req.after_outside_text and not self._is_local_shared_list_read(req, item, ability):
            return True
        if _sends_or_unknown(ability):
            return True
        if ability.action in ("collection.clear", "collection.remove", "collection.update"):
            return True
        if self._chosen_to_run(req, ability):
            return False
        changes = ability.effect == "changes" or self._classify_tool(ability)[0] == "changes"
        ours_to_undo = ability.action != "tool.call" or not changes or req.homie_can_undo
        return self._registry.requires_ask(req.home_id, req.item_id) or not ours_to_undo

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

    def _evaluate(
        self, request: GateRequest, asked_from: AskedFrom, item: Item | None
    ) -> tuple[Verdict, str]:
        verdict: Verdict = "yes"
        reason = "allowed"
        if request.private is None or request.after_outside_text is None:
            return "no", "missing_fact"
        if item is None or not self._registry.is_enabled(request.home_id, request.item_id):
            return "no", "not_allowed"
        ability = ability_of(item, request.ability_id)
        if ability is None:
            return "no", "unknown_ability"
        blocked = self._classify_tool(ability)[1]
        if ability.action not in SAFE_ACTIONS or blocked:
            verdict = "no"
            reason = "forbidden_action" if ability.action not in SAFE_ACTIONS else blocked
        elif not set(item.needs_parts).issubset(set(request.patch_parts)):
            verdict, reason = "no", "missing_parts"
        elif request.private and (
            not request.shared_this_answer
            if request.patch_shared
            # A patch set as theirs may save it but never reads it back.
            else ability.action == "collection.list"
        ):
            verdict, reason = "no", "private_to_phone"
        elif self._needs_yes(request, item, ability):
            if self._covered(request, asked_from, item):
                reason = "wider_yes"
            elif not self._consume_approval(request, item_digest(item)):
                verdict, reason = "ask", "needs_approval"
        return verdict, reason

    def decide(self, request: GateRequest, asked_from: AskedFrom = UNKNOWN) -> GateDecision:
        """Return yes, no or ask for the request, using up a matching approval at most once.

        The decision comes from one read of the item and names that version's digest; a yes or
        an ask for a version replaced while the gate was deciding becomes a no.
        """
        item = self._registry.find(request.home_id, request.item_id)
        reviewed = "" if item is None else item_digest(item)
        verdict, reason = self._evaluate(request, asked_from, item)
        if verdict != "no" and reviewed != self._registry.digest(request.home_id, request.item_id):
            verdict, reason = "no", "changed_item"
        return self._decision(request, verdict, reason, reviewed)

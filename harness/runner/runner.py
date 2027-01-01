"""Ability runner: enforces fresh gate decisions, declared scope, and container policy."""

import hashlib
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from contracts.generated.homie_item_1 import ItemAbilitiesItem
from harness.gate.gate import GateDecision, compute_payload_digest, item_digest
from harness.ports.clock import ClockPort
from harness.ports.errors import PortError, PortTimeoutError
from harness.ports.tools import ToolPort
from harness.records.service import RecordsService
from harness.registry.registry import Registry

TOOL_DEADLINE_S = 10.0
RunStatus = Literal["done", "refused", "failed", "uncertain"]


def receipt_for(home_id: str, patch_id: str, request_id: str) -> str:
    """Bounded, stable receipt for one request of one patch of one home.

    The same value is the store's receipt and the public one, so it fits the
    homie.answer/1 receipt_id limit of 64 and undo needs no lookup table.
    """
    scoped = f"{home_id}\0{patch_id}\0{request_id}"
    return "rc-" + hashlib.sha256(scoped.encode("utf-8")).hexdigest()[:40]


@dataclass(frozen=True)
class RunInput:
    """Inputs for executing one approved ability."""

    home_id: str
    item_id: str
    request_id: str
    payload_digest: str
    value: str = ""
    target_receipt_id: str = ""
    patch_id: str = ""


@dataclass(frozen=True)
class RunResult:
    """Outcome of running one ability."""

    status: RunStatus
    reason: str
    added: bool = False
    receipt_id: str = ""
    lines: tuple[str, ...] = ()
    # The port error behind a failed or uncertain run, by name only.
    error: str = ""

    @property
    def saved(self) -> Literal["unknown", "yes", "no"]:
        """Whether the run changed anything Homie keeps."""
        mutated = self.status == "done" and self.reason in ("removed", "changed")
        done = "yes" if self.added or mutated else "no"
        return done if self.status != "uncertain" else "unknown"

    def repeats(self, own_receipt: str) -> bool:
        """Whether the same request had already done this, so this time did nothing."""
        return self.receipt_id == own_receipt and not self.added


@dataclass(frozen=True)
class ContainerPolicy:
    """Declared isolation limits for an extension container (RUN-5)."""

    mounts_host_data: bool
    mounts_docker_socket: bool
    shares_container_network: bool
    memory_mb: int
    egress_hosts: tuple[str, ...]
    approved_hosts: tuple[str, ...]


def validate_container_policy(policy: ContainerPolicy) -> list[str]:
    """Return a list of policy violations for an extension container."""
    violations: list[str] = []
    if policy.mounts_host_data:
        violations.append("mounts_host_data")
    if policy.mounts_docker_socket:
        violations.append("mounts_docker_socket")
    if policy.shares_container_network:
        violations.append("shares_container_network")
    if policy.memory_mb <= 0:
        violations.append("missing_memory_limit")
    unapproved = set(policy.egress_hosts) - set(policy.approved_hosts)
    if unapproved:
        violations.append(f"unapproved_egress:{','.join(sorted(unapproved))}")
    return violations


class Runner:
    """Executes one generic ability at a time under a fresh gate decision (RUN-1..4)."""

    def __init__(
        self,
        records: RecordsService,
        registry: Registry,
        clock: ClockPort,
        *,
        max_decision_age_s: float = 5.0,
        tools: ToolPort | None = None,
    ) -> None:
        self._records = records
        self._registry = registry
        self._clock = clock
        self._max_decision_age_s = max_decision_age_s
        self._used_decisions: set[str] = set()
        self._tools = tools
        self.clock_actions: Callable[[str, str, str, str], RunResult] | None = None

    def target_digest(self, connection: str) -> str:
        """Return the resolved destination digest for a tool connection, or '' if unbound."""
        if self._tools is None or not connection:
            return ""
        return self._tools.target_digest(connection, deadline_s=1.0)

    def _valid_decision(
        self, decision: GateDecision, ability: ItemAbilitiesItem, run_input: RunInput
    ) -> bool:
        now = self._clock.now(deadline_s=1.0)
        expected = compute_payload_digest(
            run_input.item_id, ability.id, run_input.value, run_input.target_receipt_id
        )
        return (
            decision.verdict == "yes"
            and bool(decision.decision_id)
            and decision.decision_id not in self._used_decisions
            and decision.home_id == run_input.home_id
            and decision.item_id == run_input.item_id
            and decision.ability_id == ability.id
            and decision.payload_digest == expected
            and run_input.payload_digest == expected
            and 0 <= now - decision.decided_at <= self._max_decision_age_s
        )

    def _execute_collection_mutate(
        self, ability: ItemAbilitiesItem, run_input: RunInput
    ) -> RunResult:
        ref = run_input.target_receipt_id
        bound = ref.rsplit("@", 1) if "@" in ref else None
        if ability.action == "collection.remove":
            if bound is not None:
                removed = self._records.remove_entry(
                    run_input.home_id, ability.collection, bound[0], expected_revision=int(bound[1])
                )
            else:
                removed = self._records.remove(
                    run_input.home_id, ability.collection, run_input.value
                )
            return RunResult(
                status="done" if removed else "failed",
                reason="removed" if removed else "missing",
            )
        if ability.action == "collection.update":
            sep_count = run_input.value.count(" => ") + run_input.value.count(" -> ")
            if sep_count != 1:
                return RunResult(status="failed", reason="not_an_entry")
            sep = " => " if " => " in run_input.value else " -> "
            old_val, new_val = (p.strip() for p in run_input.value.split(sep, 1))
            if not (old_val and new_val):
                updated = False
            elif bound is not None:
                updated = self._records.edit_entry_if(
                    run_input.home_id,
                    ability.collection,
                    bound[0],
                    new_val,
                    expected_revision=int(bound[1]),
                )
            else:
                updated = self._records.update(
                    run_input.home_id, ability.collection, old_val, new_val
                )
            return RunResult(
                status="done" if updated else "failed",
                reason="changed" if updated else "missing",
            )
        count = self._records.clear(run_input.home_id, ability.collection)
        return RunResult(
            status="done" if count > 0 else "failed",
            reason="removed" if count > 0 else "missing",
        )

    def _execute(self, ability: ItemAbilitiesItem, run_input: RunInput) -> RunResult:
        if ability.action == "collection.add":
            receipt_id = receipt_for(run_input.home_id, run_input.patch_id, run_input.request_id)
            out = self._records.add(
                run_input.home_id,
                ability.collection,
                run_input.value,
                dedupe=ability.dedupe,
                receipt_id=receipt_id,
            )
            reason = "added" if out.added else "exists" if out.entry_id else "undone"
            return RunResult(
                status="done", reason=reason, added=out.added, receipt_id=out.receipt_id
            )
        if ability.action == "tool.call":
            return self._call_tool(ability, run_input)
        if ability.action.startswith("clock."):
            return self._call_clock(ability, run_input)
        if ability.action == "collection.list":
            entries = self._records.read(run_input.home_id, ability.collection)
            return RunResult(status="done", reason="listed", lines=tuple(e.value for e in entries))
        if ability.action in ("collection.remove", "collection.update", "collection.clear"):
            return self._execute_collection_mutate(ability, run_input)
        undo = self._records.undo(
            run_input.home_id, run_input.target_receipt_id, collection=ability.collection
        )
        return RunResult(status="done" if undo.undone else "failed", reason=undo.reason)

    def _call_clock(self, ability: ItemAbilitiesItem, run_input: RunInput) -> RunResult:
        if self.clock_actions is None:
            return RunResult(status="failed", reason="no_clock")
        return self.clock_actions(
            ability.action, run_input.home_id, run_input.value, run_input.patch_id
        )

    def _call_tool(self, ability: ItemAbilitiesItem, run_input: RunInput) -> RunResult:
        if self._tools is None:
            return RunResult(status="failed", reason="no_tools")
        reply = self._tools.call(
            ability.connection, ability.tool, run_input.value, deadline_s=TOOL_DEADLINE_S
        )
        return RunResult(status="done", reason="called", lines=(reply,))

    def _checked(
        self, decision: GateDecision, ability: ItemAbilitiesItem, run_input: RunInput
    ) -> ItemAbilitiesItem | str:
        """Return the ability to run, or why the run is refused.

        One read of the item gives both the version checked against the decision and the
        ability that runs, so a replacement in between can never borrow the decision.
        """
        item = self._registry.find(run_input.home_id, run_input.item_id)
        needs_col = ability.action != "tool.call" and not ability.action.startswith("clock.")
        if (
            item is None
            or not self._registry.is_enabled(run_input.home_id, run_input.item_id)
            or (needs_col and ability.collection not in item.collections)
        ):
            return "undeclared_collection"
        # Bind the decision to the item version the gate reviewed: a replacement
        # installed and switched on since then needs a new decision.
        if not decision.item_digest or decision.item_digest != item_digest(item):
            return "changed_item"
        # Bind the decision to the ability registered now under the approved ID:
        # a plan whose action, collection or options differ is refused.
        registered = next((a for a in item.abilities if a.id == decision.ability_id), None)
        if registered is None or registered != ability:
            return "changed_ability"
        if not self._valid_decision(decision, ability, run_input):
            return "invalid_decision"
        return registered

    def run(
        self,
        decision: GateDecision,
        ability: ItemAbilitiesItem,
        run_input: RunInput,
    ) -> RunResult:
        """Carry out the ability once, only under a fresh, matching gate decision."""
        checked = self._checked(decision, ability, run_input)
        if isinstance(checked, str):
            return RunResult(status="refused", reason=checked)
        self._used_decisions.add(decision.decision_id)
        try:
            return self._execute(checked, run_input)
        except PortTimeoutError as exc:
            return RunResult(status="uncertain", reason="timeout", error=type(exc).__name__)
        except PortError as exc:
            return RunResult(status="failed", reason="execution_error", error=type(exc).__name__)

"""Ability runner: enforces fresh gate decisions, declared scope, and container policy."""

from dataclasses import dataclass
from typing import Literal

from contracts.generated.homie_item_1 import ItemAbilitiesItem
from harness.gate.gate import GateDecision
from harness.ports.clock import ClockPort
from harness.ports.errors import PortTimeoutError, StorageError
from harness.records.service import RecordsService
from harness.registry.registry import Registry

RunStatus = Literal["done", "refused", "failed", "uncertain"]


@dataclass(frozen=True)
class RunInput:
    """Inputs for executing one approved ability."""

    home_id: str
    item_id: str
    request_id: str
    payload_digest: str
    value: str = ""
    target_receipt_id: str = ""


@dataclass(frozen=True)
class RunResult:
    """Outcome of running one ability."""

    status: RunStatus
    reason: str
    added: bool = False
    receipt_id: str = ""
    lines: tuple[str, ...] = ()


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
    ) -> None:
        self._records = records
        self._registry = registry
        self._clock = clock
        self._max_decision_age_s = max_decision_age_s

    def _valid_decision(
        self, decision: GateDecision, ability: ItemAbilitiesItem, run_input: RunInput
    ) -> bool:
        now = self._clock.now(deadline_s=1.0)
        return (
            decision.verdict == "yes"
            and decision.home_id == run_input.home_id
            and decision.item_id == run_input.item_id
            and decision.ability_id == ability.id
            and decision.payload_digest == run_input.payload_digest
            and 0 <= now - decision.decided_at <= self._max_decision_age_s
        )

    def _execute(self, ability: ItemAbilitiesItem, run_input: RunInput) -> RunResult:
        if ability.action == "collection.add":
            out = self._records.add(
                run_input.home_id,
                ability.collection,
                run_input.value,
                dedupe=ability.dedupe,
                receipt_id=run_input.request_id,
            )
            return RunResult(
                status="done",
                reason="added" if out.added else "exists",
                added=out.added,
                receipt_id=out.receipt_id,
            )
        if ability.action == "collection.list":
            entries = self._records.read(run_input.home_id, ability.collection)
            return RunResult(
                status="done",
                reason="listed",
                lines=tuple(e.value for e in entries),
            )
        undo = self._records.undo(run_input.home_id, run_input.target_receipt_id)
        return RunResult(
            status="done" if undo.undone else "failed",
            reason=undo.reason,
        )

    def run(
        self,
        decision: GateDecision,
        ability: ItemAbilitiesItem,
        run_input: RunInput,
    ) -> RunResult:
        if not self._valid_decision(decision, ability, run_input):
            return RunResult(status="refused", reason="invalid_decision")
        item = self._registry.find(run_input.home_id, run_input.item_id)
        if item is None or ability.collection not in item.collections:
            return RunResult(status="refused", reason="undeclared_collection")
        try:
            return self._execute(ability, run_input)
        except PortTimeoutError:
            return RunResult(status="uncertain", reason="timeout")
        except StorageError:
            return RunResult(status="failed", reason="storage_error")

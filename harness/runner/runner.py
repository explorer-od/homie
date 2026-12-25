"""Ability runner: enforces fresh gate decisions, declared scope, and container policy (stub)."""

from dataclasses import dataclass
from typing import Literal

from contracts.generated.homie_item_1 import ItemAbilitiesItem
from harness.gate.gate import GateDecision
from harness.ports.clock import ClockPort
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
    """Return a list of policy violations for an extension container (stub)."""
    raise NotImplementedError


class Runner:
    """Executes one generic ability at a time under a fresh gate decision (stub)."""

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

    def run(
        self,
        decision: GateDecision,
        ability: ItemAbilitiesItem,
        run_input: RunInput,
    ) -> RunResult:
        raise NotImplementedError

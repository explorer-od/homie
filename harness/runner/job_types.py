"""What a job is given and what it answers, shared by the coordinator and undo."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.gate import Gate
from harness.gate.wider import Length, PatchOwners
from harness.ports.clock import ClockPort
from harness.ports.engine import EnginePort
from harness.ports.log import Value
from harness.records.export_grants import ExportGrantStore
from harness.records.memory import MemoryStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.job_record import Ended, Job, Step
from harness.runner.runner import Runner


def always(_home_id: str, _patch_id: str) -> bool:
    """A job's patch, when nobody keeps a list of patches."""
    return True


def no_owners(_home_id: str, _patch_id: str) -> PatchOwners | None:
    """Patch ownership when nobody supplies it."""
    return None


@dataclass(frozen=True)
class JobFact:
    """One thing that happened in a job, for the log: numbers, ids and fixed words only.

    ``receipt`` stands for the request it belongs to, since a request's own id may hold words.
    """

    receipt: str
    event: str
    fields: Mapping[str, Value]


def quiet(_fact: JobFact) -> None:
    """The log when nobody is keeping one."""


@dataclass(frozen=True)
class JobParts:
    """The parts of the harness a job works through."""

    records: RecordsService
    registry: Registry
    gate: Gate
    runner: Runner
    engine: EnginePort
    clock: ClockPort
    log: Callable[[JobFact], None] = quiet
    patch_present: Callable[[str, str], bool] = always
    patch_owners: Callable[[str, str], PatchOwners | None] = no_owners
    memory: MemoryStore | None = None
    export_grants: ExportGrantStore | None = None
    provider_receiver: str = ""
    local_engine: bool = False


@dataclass(frozen=True)
class JobRequest:
    """One request that starts a job, with the identity the key proved."""

    home_id: str
    patch_id: str
    patch_parts: tuple[str, ...]
    request_id: str
    language: str
    text: str
    direct: tuple[str, str] | None = None


@dataclass(frozen=True)
class Choice:
    """One ability offered to this job, with the item that holds it."""

    item: Item
    ability: ItemAbilitiesItem


def choices(registry: Registry, job: Job) -> dict[str, Choice]:
    """The abilities switched on for this home that this patch can use now."""
    items = registry.offered_on(job.home_id, job.patch_parts)
    return {a.id: Choice(item, a) for item in items for a in item.abilities}


@dataclass(frozen=True)
class JobConfig:
    """Limits and prices of the engine; the version is recorded with every job."""

    version: str = "1"
    max_rounds: int = 6
    burst_deadline_s: float = 30.0
    approval_ttl_s: float = 3600.0
    job_cost: float = 10.0
    day_cost: float = 50.0
    total_cost: float = 1000.0
    job_seconds: float = 120.0
    day_seconds: float = 900.0
    price_in_per_million: float = 0.0
    price_out_per_million: float = 0.0


@dataclass(frozen=True)
class JobOutcome:
    """Where a job stands, for the answer. ``steps`` holds what was tried."""

    status: Ended
    job_id: str
    text: str = ""
    steps: tuple[Step, ...] = ()
    approval_id: str = ""
    request_id: str = ""
    language: str = "en"
    patch_id: str = ""
    claimed_by: str = ""


@dataclass(frozen=True)
class ReplyOptions:
    """Verified phone caller details attached to an approval reply (006 T05)."""

    person: str = ""
    lasts: Length = "once"
    until: int = 0
    claim: bool = False
    membership: str = ""

"""Stub for CON-10 red commit."""

from dataclasses import dataclass

from harness.records.service import RecordsService


class PreDispatchError(RuntimeError):
    """Stub."""


@dataclass(frozen=True)
class ModelTurnResult:
    """Stub."""

    reply: str
    provider: str
    measured_cost_inr: float | None
    summary: str
    receiver: str = ""


@dataclass(frozen=True)
class ModelRunRequest:
    """Stub."""

    reservation_id: str
    timestamp: int
    max_cost_inr: float
    owner: str = ""
    words: str = ""
    public: bool = False


@dataclass(frozen=True)
class HomeBudgetPolicy:
    """Stub."""

    records: RecordsService
    home: str

    def run_model(self, day: str, request: ModelRunRequest, call_model: object) -> object:
        raise NotImplementedError

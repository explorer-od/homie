"""The settings of the engine: which one, which model, its prices and its limits (APP-1, R13)."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from harness.runner.job_types import JobConfig

ENGINE_KEYS = (
    "engine",
    "engine_model",
    "google_project",
    "engine_profile",
    "engine_price_in",
    "engine_price_out",
    "engine_day_cost",
    "engine_total_cost",
)


@dataclass(frozen=True)
class EngineSettings:
    """Off unless the owner turns it on."""

    kind: str = "off"
    model: str = ""
    project: str = ""
    config: JobConfig = field(default_factory=JobConfig)


def load_engine(env: Mapping[str, str]) -> EngineSettings:
    """Read the engine's settings, naming any that is wrong or missing."""
    raise NotImplementedError

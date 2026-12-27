"""The settings of the engine: which one, which model, its prices and its limits (APP-1, R13)."""

import math
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from urllib.parse import urlsplit

from harness.app.keys import ConfigError
from harness.runner.job_types import JobConfig

ENGINE_KEYS = (
    "engine",
    "engine_model",
    "engine_profile",
    "engine_price_in",
    "engine_price_out",
    "engine_day_cost",
    "engine_total_cost",
    "mcp_servers",
)
# Provider adapters register their required env names at the wiring boundary.
KINDS: dict[str, tuple[str, ...]] = {}


def register_kind(kind: str, required_env: tuple[str, ...]) -> None:
    """Register one engine provider kind and the environment names it requires."""
    KINDS[kind] = required_env


@dataclass(frozen=True)
class EngineSettings:
    """Off unless the owner turns it on."""

    kind: str = "off"
    model: str = ""
    own: tuple[tuple[str, str], ...] = ()
    config: JobConfig = field(default_factory=JobConfig)
    own: tuple[tuple[str, str], ...] = ()

    def __post_init__(self) -> None:
        if not self.project:
            object.__setattr__(self, "project", self.setting("HOMIE_GOOGLE_PROJECT"))

    def setting(self, name: str, default: str = "") -> str:
        """Return one provider-specific setting captured for this engine kind."""
        return dict(self.own).get(name, default)

    def setting(self, name: str, default: str = "") -> str:
        """Return one provider-specific setting captured for this engine kind."""
        return dict(self.own).get(name, default)

    @property
    def project(self) -> str:
        """Convenience accessor for the Google project setting when present."""
        return self.setting("HOMIE_GOOGLE_PROJECT")


def _amount(env: Mapping[str, str], name: str, default: float) -> float:
    """A positive amount of money; with no default the setting is needed."""
    raw = env.get(name, "").strip()
    try:
        value = float(raw) if raw else default
    except ValueError:
        raise ConfigError(f"{name} must be a number above zero") from None
    if not (math.isfinite(value) and value > 0):
        raise ConfigError(f"{name} must be a number above zero")
    return value


def _needed(env: Mapping[str, str], name: str) -> str:
    value = env.get(name, "").strip()
    if not value:
        raise ConfigError(f"{name} is needed when HOMIE_ENGINE is on")
    return value


def _plain_address(address: str) -> bool:
    """An http address with a host, and nothing in it that could be a key."""
    try:
        parts = urlsplit(address)
        _ = parts.port  # reading it checks it
    except ValueError:
        return False
    return (
        parts.scheme in ("http", "https")
        and bool(parts.hostname)
        and "@" not in parts.netloc
        and not parts.query
        and not parts.fragment
        and not any(c.isspace() for c in address)
    )


def _servers(env: Mapping[str, str]) -> tuple[tuple[str, str], ...]:
    """Tool servers, written as name=address and separated by commas."""
    found: dict[str, str] = {}
    for part in filter(None, (p.strip() for p in env.get("HOMIE_MCP_SERVERS", "").split(","))):
        name, _, address = part.partition("=")
        if not name or name != name.strip() or name in found or not _plain_address(address):
            raise ConfigError(
                "HOMIE_MCP_SERVERS must be name=http://host/path, comma separated, "
                "each name once, with no user, query or space"
            )
        found[name] = address
    return tuple(found.items())


def load_engine(
    env: Mapping[str, str], kinds: Mapping[str, tuple[str, ...]] | None = None
) -> EngineSettings:
    """Read the engine's settings, naming any that is wrong or missing."""
    kinds = KINDS if kinds is None else kinds
    kind = env.get("HOMIE_ENGINE", "off").strip() or "off"
    servers = _servers(env)  # a wrong setting is reported even while the engine is off
    if kind == "off":
        return EngineSettings()
    if kind not in kinds:
        raise ConfigError(f"HOMIE_ENGINE must be 'off' or one of: {', '.join(sorted(kinds))}")
    base = JobConfig()
    model = _needed(env, "HOMIE_ENGINE_MODEL")
    own = tuple((name, _needed(env, name)) for name in kinds[kind])
    config = replace(
        base,
        version=env.get("HOMIE_ENGINE_PROFILE", "").strip() or base.version,
        # Without prices the cost limits could never be reached, so both are needed.
        price_in_per_million=_amount(env, "HOMIE_ENGINE_PRICE_IN", 0.0),
        price_out_per_million=_amount(env, "HOMIE_ENGINE_PRICE_OUT", 0.0),
        day_cost=_amount(env, "HOMIE_ENGINE_DAY_COST", base.day_cost),
        total_cost=_amount(env, "HOMIE_ENGINE_TOTAL_COST", base.total_cost),
    )
    return EngineSettings(kind, model, config=config, own=own)

"""Server settings loader (APP-1)."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

KNOWN_KEYS = frozenset(
    {"HOMIE_HOST", "HOMIE_PORT", "HOMIE_DATA_DIR", "HOMIE_MASTER_KEY", "HOMIE_MODE"}
)
MIN_PORT = 1
MAX_PORT = 65535


class ConfigError(ValueError):
    """Raised when a required or optional setting is invalid."""


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings for Homie."""

    host: str
    port: int
    data_dir: Path
    master_key: str
    mode: Literal["home", "cloud"] = "home"


def load_settings(env: Mapping[str, str]) -> Settings:
    """Validate environment settings and fail naming any bad setting."""
    for key in sorted(env):
        if key.startswith("HOMIE_") and key not in KNOWN_KEYS:
            raise ConfigError(f"unknown setting: {key}")

    master_key = env.get("HOMIE_MASTER_KEY", "").strip()
    if not master_key:
        raise ConfigError("HOMIE_MASTER_KEY is required")

    raw_dir = env.get("HOMIE_DATA_DIR", "").strip()
    if not raw_dir:
        raise ConfigError("HOMIE_DATA_DIR is required")

    raw_port = env.get("HOMIE_PORT", "8080").strip()
    try:
        port = int(raw_port)
    except ValueError:
        raise ConfigError(f"HOMIE_PORT must be an integer, got {raw_port!r}") from None
    if not MIN_PORT <= port <= MAX_PORT:
        raise ConfigError(f"HOMIE_PORT must be between {MIN_PORT} and {MAX_PORT}")

    raw_mode = env.get("HOMIE_MODE", "home").strip()
    if raw_mode not in {"home", "cloud"}:
        raise ConfigError("HOMIE_MODE must be 'home' or 'cloud'")
    mode: Literal["home", "cloud"] = "home" if raw_mode == "home" else "cloud"

    host = env.get("HOMIE_HOST", "0.0.0.0").strip() or "0.0.0.0"
    return Settings(
        host=host,
        port=port,
        data_dir=Path(raw_dir),
        master_key=master_key,
        mode=mode,
    )

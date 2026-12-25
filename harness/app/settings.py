"""Server settings loader (APP-1)."""

import socket
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

KNOWN_KEYS = frozenset(
    {
        "HOMIE_HOST",
        "HOMIE_PORT",
        "HOMIE_DATA_DIR",
        "HOMIE_MASTER_KEY",
        "HOMIE_MODE",
        "HOMIE_BOOTSTRAP_HOME",
    }
)
MIN_PORT = 1
MAX_PORT = 65535
MIN_MASTER_KEY_LEN = 16


class ConfigError(ValueError):
    """Raised when a required or optional setting is invalid."""


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings for Homie."""

    host: str
    port: int
    data_dir: Path
    master_key: str = field(repr=False)
    mode: Literal["home", "cloud"] = "home"
    bootstrap_home: str = ""


def _validate_data_dir(raw_dir: str) -> Path:
    if not raw_dir:
        raise ConfigError("HOMIE_DATA_DIR is required")
    data_dir = Path(raw_dir)
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        raise ConfigError("HOMIE_DATA_DIR is not a writable directory") from None
    return data_dir


def _validate_host(raw_host: str, port: int) -> str:
    host = raw_host or "127.0.0.1"
    try:
        socket.getaddrinfo(host, port)
    except OSError:
        raise ConfigError("HOMIE_HOST is not a valid host") from None
    return host


def load_settings(env: Mapping[str, str]) -> Settings:
    """Validate environment settings and fail naming any bad setting."""
    for key in sorted(env):
        if key.startswith("HOMIE_") and key not in KNOWN_KEYS:
            raise ConfigError(f"unknown setting: {key}")

    master_key = env.get("HOMIE_MASTER_KEY", "").strip()
    if len(master_key) < MIN_MASTER_KEY_LEN:
        raise ConfigError("HOMIE_MASTER_KEY is required and must be at least 16 characters")

    data_dir = _validate_data_dir(env.get("HOMIE_DATA_DIR", "").strip())

    raw_port = env.get("HOMIE_PORT", "8080").strip()
    try:
        port = int(raw_port)
    except ValueError:
        raise ConfigError("HOMIE_PORT must be an integer") from None
    if not MIN_PORT <= port <= MAX_PORT:
        raise ConfigError(f"HOMIE_PORT must be between {MIN_PORT} and {MAX_PORT}")

    raw_mode = env.get("HOMIE_MODE", "home").strip()
    if raw_mode not in {"home", "cloud"}:
        raise ConfigError("HOMIE_MODE must be 'home' or 'cloud'")
    mode: Literal["home", "cloud"] = "home" if raw_mode == "home" else "cloud"

    host = _validate_host(env.get("HOMIE_HOST", "127.0.0.1").strip(), port)
    return Settings(
        host=host,
        port=port,
        data_dir=data_dir,
        master_key=master_key,
        mode=mode,
        bootstrap_home=env.get("HOMIE_BOOTSTRAP_HOME", "").strip(),
    )

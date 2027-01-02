"""Server settings loader (APP-1)."""

import socket
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, cast

from harness.app.engine_settings import ENGINE_KEYS, EngineSettings, load_engine
from harness.app.keys import ConfigError, read_key_file
from harness.app.wiring import ENGINE_KINDS

BASE_KNOWN_KEYS = frozenset(
    {
        "HOMIE_HOST",
        "HOMIE_PORT",
        "HOMIE_PATCH_PORT",
        "HOMIE_DATA_DIR",
        "HOMIE_MASTER_KEY",
        "HOMIE_MODE",
        "HOMIE_BOOTSTRAP_HOME",
        "HOMIE_CONFIG_FILE",
        "HOMIE_MASTER_KEY_FILE",
        "HOMIE_SWITCH_ON",
        "HOMIE_ALLOWED_HOSTS",
    }
) | {f"HOMIE_{key.upper()}" for key in ENGINE_KEYS}
# What the settings file may hold. A secret never goes in it, only the path of one.
FILE_KEYS = (
    "allowed_hosts",
    "bootstrap_home",
    "data_dir",
    "host",
    "master_key_file",
    "mode",
    "patch_port",
    "port",
    "switch_on",
    *ENGINE_KEYS,
)
KEY_SOURCES = ("HOMIE_MASTER_KEY", "HOMIE_MASTER_KEY_FILE")
AMOUNT_KEYS = ("engine_price_in", "engine_price_out", "engine_day_cost", "engine_total_cost")
MIN_PORT = 1
MAX_PORT = 65535
MIN_MASTER_KEY_LEN = 16


@dataclass(frozen=True)
class Settings:
    """Validated runtime settings for Homie."""

    host: str
    port: int
    data_dir: Path
    master_key: str = field(repr=False)
    mode: Literal["home", "cloud"] = "home"
    bootstrap_home: str = ""
    switch_on: tuple[Path, ...] = ()
    allowed_hosts: frozenset[str] = frozenset()
    # The encrypted door for patches. 0 means that there is none.
    patch_port: int = 0
    # The homes a start names, so a key can be proved on a folder with no key mark.
    named_homes: tuple[str, ...] = ()
    engine: EngineSettings = field(default_factory=EngineSettings)


def _provider_env_keys(kinds: Mapping[str, tuple[str, ...]]) -> frozenset[str]:
    return frozenset(name for names in kinds.values() for name in names)


def _provider_file_keys(kinds: Mapping[str, tuple[str, ...]]) -> frozenset[str]:
    return frozenset(name.removeprefix("HOMIE_").lower() for name in _provider_env_keys(kinds))


def _from_file(env: Mapping[str, str], extra_file_keys: frozenset[str]) -> dict[str, str]:
    """The settings file's values, named like the environment's."""
    path = env.get("HOMIE_CONFIG_FILE", "").strip()
    if not path:
        return {}
    try:
        found = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        raise ConfigError("HOMIE_CONFIG_FILE is missing or is not valid TOML") from None
    for key in sorted(found):
        if key not in FILE_KEYS and key not in extra_file_keys:
            raise ConfigError(f"unknown setting in the settings file: {key}")
    return {f"HOMIE_{key.upper()}": _as_text(key, value) for key, value in found.items()}


def _as_text(key: str, value: object) -> str:
    """One settings file value as the environment would write it, refused if of the wrong type."""
    if key in AMOUNT_KEYS and type(value) in (int, float):
        return str(value)
    if key in ("port", "patch_port"):
        if type(value) is int:
            return str(value)
        raise ConfigError(f"{key} in the settings file must be a whole number")
    if key == "switch_on" and isinstance(value, list):
        parts = cast("list[object]", value)
        if all(isinstance(part, str) and "," not in part for part in parts):
            return ",".join(cast("list[str]", parts))
    if isinstance(value, str):
        return value
    wanted = "text or a list of texts" if key == "switch_on" else "text"
    raise ConfigError(f"{key} in the settings file must be {wanted}")


def _layered(environment: Mapping[str, str], extra_file_keys: frozenset[str]) -> dict[str, str]:
    """The settings file under the environment. A key named there replaces the file's."""
    stored = _from_file(environment, extra_file_keys)
    if any(environment.get(name, "").strip() for name in KEY_SOURCES):
        stored = {name: value for name, value in stored.items() if name not in KEY_SOURCES}
    return {**stored, **environment}


def _master_key(env: Mapping[str, str], data_dir: Path) -> str:
    given = env.get("HOMIE_MASTER_KEY", "").strip()
    path = env.get("HOMIE_MASTER_KEY_FILE", "").strip()
    if given and path:
        raise ConfigError("set only one of HOMIE_MASTER_KEY and HOMIE_MASTER_KEY_FILE")
    if path:
        return read_key_file(Path(path), data_dir)
    if len(given) < MIN_MASTER_KEY_LEN:
        raise ConfigError("HOMIE_MASTER_KEY is required and must be at least 16 characters")
    return given


def _patch_port(raw: str, port: int) -> int:
    """The port of the encrypted door, or 0 when there is none."""
    if not raw:
        return 0
    found = int(raw) if raw.isdecimal() else 0
    if not MIN_PORT <= found <= MAX_PORT or found == port:
        raise ConfigError(f"HOMIE_PATCH_PORT must be {MIN_PORT} to {MAX_PORT} and not HOMIE_PORT")
    return found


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


def load_settings(
    environment: Mapping[str, str],
    *,
    engine_kinds: Mapping[str, tuple[str, ...]] | None = None,
) -> Settings:
    """Validate the settings file and environment, and fail naming any bad setting."""
    kinds: Mapping[str, tuple[str, ...]] = ENGINE_KINDS if engine_kinds is None else engine_kinds
    known_keys = BASE_KNOWN_KEYS | _provider_env_keys(kinds)
    for key in sorted(environment):
        if key.startswith("HOMIE_") and key not in known_keys:
            raise ConfigError(f"unknown setting: {key}")
    env = _layered(environment, _provider_file_keys(kinds))

    data_dir = _validate_data_dir(env.get("HOMIE_DATA_DIR", "").strip())
    master_key = _master_key(env, data_dir)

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
        patch_port=_patch_port(env.get("HOMIE_PATCH_PORT", "").strip(), port),
        data_dir=data_dir,
        master_key=master_key,
        mode=mode,
        bootstrap_home=env.get("HOMIE_BOOTSTRAP_HOME", "").strip(),
        switch_on=tuple(
            Path(part.strip()) for part in env.get("HOMIE_SWITCH_ON", "").split(",") if part.strip()
        ),
        allowed_hosts=frozenset(
            part.strip() for part in env.get("HOMIE_ALLOWED_HOSTS", "").split(",") if part.strip()
        ),
        engine=load_engine(env, kinds=kinds),
    )

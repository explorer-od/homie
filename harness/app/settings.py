"""Server settings loader (stub for red commit)."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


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
    """Validate environment settings and fail naming any bad setting (stub)."""
    raise NotImplementedError

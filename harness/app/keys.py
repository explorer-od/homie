"""The main key: read from a file and made once (APP-1)."""

from pathlib import Path


class ConfigError(ValueError):
    """Raised when a required or optional setting is invalid."""


def read_key_file(path: Path, data_dir: Path) -> str:
    """Return the key in the file, or refuse a file that isn't safe to use."""
    raise NotImplementedError("not implemented")


def create_key_file(path: Path) -> bool:
    """Make a new key readable only by its owner. Never replace one; say whether it was made."""
    raise NotImplementedError("not implemented")

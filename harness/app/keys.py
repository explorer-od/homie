"""The main key: read from a file, made once, and matched against the stored data (APP-1)."""

from pathlib import Path


def read_key_file(path: Path, data_dir: Path) -> str:
    """Return the key in the file, or refuse a file that isn't safe to use."""
    raise NotImplementedError("not implemented")


def create_key_file(path: Path) -> bool:
    """Make a new key readable only by its owner. Never replace one; say whether it was made."""
    raise NotImplementedError("not implemented")


def confirm_key(data_dir: Path, master_key: str) -> None:
    """Refuse a key that isn't the one the stored data was written with."""
    raise NotImplementedError("not implemented")
